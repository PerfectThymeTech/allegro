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
