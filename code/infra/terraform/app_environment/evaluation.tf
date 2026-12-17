locals {
  evaluation        = var.app_environment.evaluation
  evaluation_active = try(local.evaluation.image_digest != null, false)
  evaluation_client = try(local.evaluation.bind_management, false)
  evaluation_image  = "ghcr.io/perfectthymetech/allegro/evaluation"
  evaluation_origin = local.evaluation_active ? "https://${local.evaluation.name}.internal.${module.container_app_environment.default_domain}" : null
  evaluation_settings = local.evaluation_active ? {
    EVALUATION_ENVIRONMENT       = var.environment.name
    EVALUATION_TENANT            = var.environment.tenant_id
    EVALUATION_ISSUER            = local.management_origin
    EVALUATION_AUDIENCE          = local.evaluation_origin
    EVALUATION_TESTER_ROLE       = var.app_environment.identity.roles.tester
    EVALUATION_VERIFICATION_KEYS = jsonencode(merge(var.evaluation_previous_public_keys, { (local.evaluation.key_id) = module.evaluation_key[0].public_key_pem }))
    EVALUATION_DATABASE          = module.data_store.database_name
    EVALUATION_COSMOS_ENDPOINT   = module.data_store.endpoint
    EVALUATION_BLOB_ENDPOINT     = "https://${local.evaluation.storage_account}.blob.core.windows.net/"
  } : {}
}

module "evaluation_storage" {
  count  = local.evaluation == null ? 0 : 1
  source = "../modules/evaluation-storage"

  name              = local.evaluation.storage_account
  resource_group_id = azurerm_resource_group.apps.id
  location          = var.environment.location
  tags              = local.tags
}

module "evaluation_endpoint" {
  count  = length(module.evaluation_storage)
  source = "../modules/private-endpoint"

  name                 = "pe-${local.evaluation.storage_account}"
  resource_group_name  = azurerm_resource_group.apps.name
  location             = var.environment.location
  subnet_id            = local.network.private_endpoint_subnet_id
  target_resource_id   = module.evaluation_storage[0].id
  subresource_names    = ["blob"]
  private_dns_zone_ids = [local.zones["blob"]]
  tags                 = local.tags
}

resource "azurerm_user_assigned_identity" "evaluation" {
  for_each = local.evaluation_active ? toset(["api", "purge"]) : toset([])

  name                = "id-${local.evaluation.name}-${each.key}"
  resource_group_name = azurerm_resource_group.apps.name
  location            = var.environment.location
  tags                = local.tags
}

resource "azurerm_role_definition" "evaluation" {
  for_each = azurerm_user_assigned_identity.evaluation

  name  = "${local.evaluation.name}-${each.key}-objects"
  scope = azurerm_resource_group.apps.id
  permissions {
    actions = ["Microsoft.Storage/storageAccounts/blobServices/containers/read"]
    data_actions = [
      for operation in concat(["read", "delete"], each.key == "api" ? ["write", "tags/write"] : []) :
      "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/${operation}"
    ]
  }
}

resource "azurerm_role_assignment" "evaluation" {
  for_each = azurerm_user_assigned_identity.evaluation

  scope              = module.evaluation_storage[0].container_id
  role_definition_id = azurerm_role_definition.evaluation[each.key].role_definition_resource_id
  principal_id       = each.value.principal_id
}

module "evaluation_key" {
  count  = local.evaluation_active ? 1 : 0
  source = "../modules/permit-key"
  key_id = local.evaluation.key_id
}

module "evaluation_secret" {
  count     = local.evaluation_active ? 1 : 0
  source    = "../modules/key-vault-secret"
  name      = "evaluation-private-key"
  vault_id  = module.secret_store.id
  vault_uri = module.secret_store.vault_uri
  value     = module.evaluation_key[0].private_key_pem
}

module "evaluation_app" {
  count  = local.evaluation_active ? 1 : 0
  source = "../modules/container-app"

  name                         = local.evaluation.name
  resource_group_name          = azurerm_resource_group.apps.name
  container_app_environment_id = module.container_app_environment.id
  user_assigned_identity_id    = azurerm_user_assigned_identity.evaluation["api"].id
  image_repository             = local.evaluation_image
  image_digest                 = local.evaluation.image_digest
  cpu                          = 1
  memory                       = "2Gi"
  target_port                  = 8000
  public_access_enabled        = false
  tags                         = local.tags
  settings = merge(local.evaluation_settings, {
    AZURE_CLIENT_ID      = azurerm_user_assigned_identity.evaluation["api"].client_id
    EVALUATION_CATALOGUE = jsonencode(local.evaluation.catalogue)
  })

  depends_on = [module.evaluation_endpoint, module.data_store_endpoint, module.data_store, azurerm_role_assignment.evaluation]
}

resource "azurerm_container_app_job" "purge" {
  count = local.evaluation_active ? 1 : 0

  name                         = "${local.evaluation.name}-purge"
  location                     = var.environment.location
  resource_group_name          = azurerm_resource_group.apps.name
  container_app_environment_id = module.container_app_environment.id
  replica_timeout_in_seconds   = 240
  replica_retry_limit          = 0
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.evaluation["purge"].id]
  }
  schedule_trigger_config {
    cron_expression          = "*/5 * * * *"
    parallelism              = 1
    replica_completion_count = 1
  }
  template {
    container {
      name   = "purge"
      image  = "${local.evaluation_image}@${local.evaluation.image_digest}"
      args   = ["purge"]
      cpu    = 0.5
      memory = "1Gi"
      dynamic "env" {
        for_each = merge(local.evaluation_settings, {
          AZURE_CLIENT_ID = azurerm_user_assigned_identity.evaluation["purge"].client_id
        })
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
  depends_on = [module.evaluation_endpoint, module.data_store_endpoint, module.data_store, azurerm_role_assignment.evaluation]
}
