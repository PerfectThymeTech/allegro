# IDs that the provider accepts, for the tests that apply the whole environment.
mock_resource "azurerm_resource_group" {
  defaults = {
    id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test"
  }
}
mock_resource "azurerm_user_assigned_identity" {
  defaults = {
    id           = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test"
    principal_id = "00000000-0000-4000-8000-000000000003"
    client_id    = "00000000-0000-4000-8000-000000000004"
    tenant_id    = "00000000-0000-4000-8000-000000000002"
  }
}
mock_data "azurerm_user_assigned_identity" {
  defaults = {
    id           = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.ManagedIdentity/userAssignedIdentities/runtime"
    principal_id = "00000000-0000-4000-8000-000000000005"
    client_id    = "00000000-0000-4000-8000-000000000006"
    tenant_id    = "00000000-0000-4000-8000-000000000002"
  }
}
mock_resource "azurerm_cosmosdb_account" {
  defaults = {
    id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.DocumentDB/databaseAccounts/test"
  }
}
mock_resource "azurerm_key_vault" {
  defaults = {
    id        = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.KeyVault/vaults/test"
    vault_uri = "https://test.vault.azure.net/"
  }
}
mock_resource "azurerm_cognitive_account" {
  defaults = {
    id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.CognitiveServices/accounts/test"
  }
}
mock_resource "azurerm_log_analytics_workspace" {
  defaults = {
    id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.OperationalInsights/workspaces/test"
  }
}
mock_resource "azurerm_monitor_action_group" {
  defaults = {
    id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Insights/actionGroups/test"
  }
}
mock_resource "azurerm_container_app_environment" {
  defaults = {
    id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.App/managedEnvironments/test"
  }
}
mock_resource "azurerm_container_app" {
  defaults = {
    id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.App/containerApps/test"
  }
}
mock_resource "azurerm_private_endpoint" {
  defaults = {
    id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Network/privateEndpoints/test"
  }
}
mock_resource "azurerm_cosmosdb_sql_role_definition" {
  defaults = {
    id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.DocumentDB/databaseAccounts/test/sqlRoleDefinitions/00000000-0000-4000-8000-000000000007"
  }
}
