# Use ARM for both objects. Hosted delivery must never open the control data plane.
resource "azapi_resource" "synthetic_storage" {
  count = local.evaluating ? 1 : 0

  type      = "Microsoft.Storage/storageAccounts@2025-01-01"
  name      = local.evaluation.names.storage
  parent_id = azurerm_resource_group.apps.id
  location  = var.environment.location
  tags      = local.tags
  body = {
    kind = "StorageV2"
    sku  = { name = "Standard_LRS" }
    properties = {
      publicNetworkAccess         = "Disabled"
      allowBlobPublicAccess       = false
      allowSharedKeyAccess        = false
      allowCrossTenantReplication = false
      minimumTlsVersion           = "TLS1_2"
      supportsHttpsTrafficOnly    = true
      networkAcls                 = { defaultAction = "Deny", bypass = "None" }
    }
  }
  depends_on = [terraform_data.synthetic]
}

resource "azapi_resource" "synthetic_container" {
  count = local.evaluating ? 1 : 0

  type      = "Microsoft.Storage/storageAccounts/blobServices/containers@2025-01-01"
  name      = "admission"
  parent_id = "${azapi_resource.synthetic_storage[0].id}/blobServices/default"
  body      = { properties = { publicAccess = "None" } }
}

module "synthetic_blob_endpoint" {
  source = "../modules/private-endpoint"
  count  = local.evaluating ? 1 : 0

  name                 = "pe-${local.evaluation.names.storage}"
  resource_group_name  = azurerm_resource_group.apps.name
  location             = var.environment.location
  subnet_id            = local.network.private_endpoint_subnet_id
  target_resource_id   = azapi_resource.synthetic_storage[0].id
  subresource_names    = ["blob"]
  private_dns_zone_ids = [local.zones.blob]
  tags                 = local.tags
}

resource "azurerm_federated_identity_credential" "synthetic" {
  count = local.evaluating ? 1 : 0

  name                      = "evaluation-dispatch"
  user_assigned_identity_id = module.synthetic_identity["dispatch"].id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = "repo:PerfectThymeTech@${local.control.owner_id}/allegro@1430241032:environment:int-evaluation"
}

locals {
  control_settings = local.evaluating ? {
    ADMISSION          = "frozen"
    AZURE_CLIENT_ID    = module.synthetic_identity["controller"].client_id
    AZURE_TENANT_ID    = var.environment.tenant_id
    CONTROL_AUDIENCE   = local.control.api_client_id
    DELIVERY_CLIENT_ID = var.environment.client_id
    REPOSITORY_OWNER   = local.control.owner_id
    DISPATCH_PRINCIPAL = module.synthetic_identity["dispatch"].principal_id
    JOB_PRINCIPAL      = module.synthetic_identity["job"].principal_id
    JOB_IDENTITY       = module.synthetic_identity["job"].id
    JOB_ID             = azurerm_container_app_job.synthetic[0].id
    JOB_SETTINGS       = jsonencode(local.supervisor_settings)
    RELEASE            = jsonencode(local.evaluation.release)
    RUN_CONTROL_SHA    = local.control.run_control_sha
    COST_CONTROLS      = jsonencode({ for k, v in local.limits : k => v if !contains(["recipient", "escalation"], k) })
    CONTROL_STATE      = "https://${local.evaluation.names.storage}.blob.core.windows.net/admission"
    CONTROL_PRIVATE_IP = module.synthetic_blob_endpoint[0].private_ip_address
  } : {}
}

resource "azurerm_container_app" "synthetic" {
  count = local.evaluating ? 1 : 0

  name                         = local.evaluation.names.controller
  resource_group_name          = azurerm_resource_group.apps.name
  container_app_environment_id = module.container_app_environment.id
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [module.synthetic_identity["controller"].id]
  }
  ingress {
    external_enabled           = true
    allow_insecure_connections = false
    target_port                = 8000
    transport                  = "http"
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }
  template {
    min_replicas = 1
    max_replicas = 1
    container {
      name   = "control"
      image  = "ghcr.io/perfectthymetech/allegro/synthetic-control@${local.control.digest}"
      cpu    = 0.25
      memory = "0.5Gi"

      dynamic "env" {
        for_each = local.control_settings
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }

  depends_on = [azurerm_role_assignment.synthetic]
}
