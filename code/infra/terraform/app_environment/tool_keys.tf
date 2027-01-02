locals {
  tool_keys = var.app_environment.tool_keys
}

# Only for the keys of tools (#739). The console alone gets a right to it, so it stays apart from the sign-in secrets.
module "tool_keys" {
  count  = local.tool_keys == null ? 0 : 1
  source = "../modules/secret-store"

  name                = local.tool_keys.name
  resource_group_name = azurerm_resource_group.apps.name
  location            = var.environment.location
  tenant_id           = var.environment.tenant_id
  network_bypass      = "None"
  tags                = local.tags
}

module "tool_keys_endpoint" {
  count  = length(module.tool_keys)
  source = "../modules/private-endpoint"

  name                 = "pe-${local.tool_keys.name}"
  resource_group_name  = azurerm_resource_group.apps.name
  location             = var.environment.location
  subnet_id            = local.network.private_endpoint_subnet_id
  target_resource_id   = module.tool_keys[count.index].id
  subresource_names    = ["vault"]
  private_dns_zone_ids = [local.zones["vault"]]
  tags                 = local.tags
}

resource "azurerm_role_definition" "tool_keys" {
  count = length(module.tool_keys)

  name              = "${local.tool_keys.name}-management"
  scope             = azurerm_resource_group.apps.id
  assignable_scopes = [azurerm_resource_group.apps.id]
  permissions {
    actions = []
    data_actions = [
      for action in ["getSecret/action", "setSecret/action", "readMetadata/action", "update/action", "recover/action", "delete"] :
      "Microsoft.KeyVault/vaults/secrets/${action}"
    ]
  }
}

resource "azurerm_role_assignment" "tool_keys" {
  count = length(module.tool_keys)

  scope              = module.tool_keys[count.index].id
  role_definition_id = azurerm_role_definition.tool_keys[count.index].role_definition_resource_id
  principal_id       = module.management_identity.principal_id
  principal_type     = "ServicePrincipal"
}

resource "azurerm_monitor_diagnostic_setting" "tool_keys" {
  count = length(module.tool_keys)

  name                       = "tool-key-access"
  target_resource_id         = module.tool_keys[count.index].id
  log_analytics_workspace_id = module.monitoring.workspace_id
  enabled_log {
    category = "AuditEvent"
  }
}
