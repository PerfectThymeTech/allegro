locals {
  recordings     = var.app_environment.recordings
  recording_name = local.recordings == null ? null : local.recordings.account_name
  recording_id   = local.recordings == null ? null : "/subscriptions/${var.environment.subscription_id}/resourceGroups/${var.app_environment.resource_group_name}/providers/Microsoft.Storage/storageAccounts/${local.recording_name}"
  recording_roles = local.recordings == null ? {} : {
    runtime = {
      principal = data.azurerm_user_assigned_identity.runtime.principal_id
      actions   = ["write", "add/action"]
    }
    management = {
      principal = module.management_identity.principal_id
      actions   = ["read", "delete"]
    }
  }
}

# Manage even the container through ARM: deployment has no path to the private data plane.
resource "azapi_resource" "recordings" {
  count = local.recordings == null ? 0 : 1

  type      = "Microsoft.Storage/storageAccounts@2025-01-01"
  name      = local.recording_name
  parent_id = azurerm_resource_group.apps.id
  location  = var.environment.location
  tags      = local.tags
  body = {
    kind = "StorageV2"
    sku  = { name = "Standard_LRS" }
    properties = {
      accessTier                   = "Hot"
      supportsHttpsTrafficOnly     = true
      minimumTlsVersion            = "TLS1_2"
      publicNetworkAccess          = "Disabled"
      networkAcls                  = { defaultAction = "Deny", bypass = "None" }
      allowBlobPublicAccess        = false
      allowCrossTenantReplication  = false
      allowSharedKeyAccess         = false
      defaultToOAuthAuthentication = true
      encryption = {
        keySource = "Microsoft.Storage"
        services  = { blob = { enabled = true } }
      }
    }
  }
}

# Azure creates the singleton default Blob service with its account.
resource "azapi_update_resource" "recording_blobs" {
  count = length(azapi_resource.recordings)

  type      = "Microsoft.Storage/storageAccounts/blobServices@2025-01-01"
  name      = "default"
  parent_id = azapi_resource.recordings[count.index].id
  body = {
    properties = {
      isVersioningEnabled            = false
      deleteRetentionPolicy          = { enabled = false }
      containerDeleteRetentionPolicy = { enabled = false }
      changeFeed                     = { enabled = false }
      restorePolicy                  = { enabled = false }
    }
  }
}

resource "azapi_resource" "recording_container" {
  count = length(azapi_update_resource.recording_blobs)

  type      = "Microsoft.Storage/storageAccounts/blobServices/containers@2025-01-01"
  name      = "recordings"
  parent_id = azapi_update_resource.recording_blobs[count.index].id
  body      = { properties = { publicAccess = "None" } }
}

resource "azapi_resource" "recording_policy" {
  count = length(azapi_resource.recordings)

  type      = "Microsoft.Storage/storageAccounts/managementPolicies@2025-01-01"
  name      = "default"
  parent_id = azapi_resource.recordings[count.index].id
  body = {
    properties = {
      policy = {
        rules = [{
          name    = "expire-test-audio"
          enabled = true
          type    = "Lifecycle"
          definition = {
            filters = { blobTypes = ["appendBlob"] }
            actions = { baseBlob = { delete = { daysAfterCreationGreaterThan = 30 } } }
          }
        }]
      }
    }
  }
}

module "recording_endpoint" {
  count  = length(azapi_resource.recordings)
  source = "../modules/private-endpoint"

  name                 = "pe-${local.recording_name}"
  resource_group_name  = azurerm_resource_group.apps.name
  location             = var.environment.location
  subnet_id            = local.network.private_endpoint_subnet_id
  target_resource_id   = azapi_resource.recordings[count.index].id
  subresource_names    = ["blob"]
  private_dns_zone_ids = [local.zones["blob"]]
  tags                 = local.tags
}

resource "azurerm_role_definition" "recordings" {
  for_each = local.recording_roles

  name              = "${local.recording_name}-${each.key}"
  scope             = azurerm_resource_group.apps.id
  assignable_scopes = [azurerm_resource_group.apps.id]
  permissions {
    actions      = []
    data_actions = [for action in each.value.actions : "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/${action}"]
  }
}

resource "azurerm_role_assignment" "recordings" {
  for_each = local.recording_roles

  scope              = "${local.recording_id}/blobServices/default/containers/recordings"
  role_definition_id = azurerm_role_definition.recordings[each.key].role_definition_resource_id
  principal_id       = each.value.principal
  principal_type     = "ServicePrincipal"

  depends_on = [azapi_resource.recording_container]
}

resource "azurerm_monitor_diagnostic_setting" "recordings" {
  count = length(azapi_update_resource.recording_blobs)

  name                       = "recording-deletions"
  target_resource_id         = azapi_update_resource.recording_blobs[count.index].id
  log_analytics_workspace_id = module.monitoring.workspace_id
  enabled_log {
    category = "StorageDelete"
  }
}
