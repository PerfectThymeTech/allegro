locals {
  # Gives the console the setting, its access and the expiry; the storage exists without it.
  evaluation_enabled = try(var.app_environment.evaluation.enabled == true, false)
}

module "evaluation_storage" {
  count  = var.app_environment.evaluation == null ? 0 : 1
  source = "../modules/evaluation-storage"

  name              = var.app_environment.evaluation.storage_account
  resource_group_id = azurerm_resource_group.apps.id
  location          = var.environment.location
  tags              = local.tags
}

module "evaluation_endpoint" {
  count  = length(module.evaluation_storage)
  source = "../modules/private-endpoint"

  name                 = "pe-${var.app_environment.evaluation.storage_account}"
  resource_group_name  = azurerm_resource_group.apps.name
  location             = var.environment.location
  subnet_id            = local.network.private_endpoint_subnet_id
  target_resource_id   = module.evaluation_storage[0].id
  subresource_names    = ["blob"]
  private_dns_zone_ids = [local.zones["blob"]]
  tags                 = local.tags
}

resource "azurerm_role_assignment" "evaluation" {
  count = local.evaluation_enabled ? 1 : 0

  scope                = "${module.evaluation_storage[0].id}/blobServices/default/containers/evaluation"
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = module.management_identity.principal_id
  principal_type       = "ServicePrincipal"

  # The ID exists before the container does.
  depends_on = [module.evaluation_storage]
}
