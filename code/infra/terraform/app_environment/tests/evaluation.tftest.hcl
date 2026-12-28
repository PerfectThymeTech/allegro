mock_provider "azurerm" {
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
}
mock_provider "azapi" {
  mock_resource "azapi_resource" {
    defaults = {
      id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Storage/storageAccounts/callerintevaluation"
    }
  }
  mock_resource "azapi_update_resource" {
    defaults = {
      id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Storage/storageAccounts/callerintevaluation/blobServices/default"
    }
  }
}
mock_provider "tls" {}

override_data {
  target = data.terraform_remote_state.bootstrap
  values = {
    outputs = {
      network = {
        network_security_group_id  = "test-nsg"
        route_table_id             = "test-route"
        private_endpoint_subnet_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Network/virtualNetworks/vnet/subnets/private"
        container_apps_subnet_id   = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Network/virtualNetworks/vnet/subnets/apps"
      }
      private_dns_zone_ids = {
        blob        = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Network/privateDnsZones/privatelink.blob.core.windows.net"
        cosmos      = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Network/privateDnsZones/privatelink.documents.azure.com"
        vault       = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Network/privateDnsZones/privatelink.vaultcore.azure.net"
        openai      = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Network/privateDnsZones/privatelink.openai.azure.com"
        cognitive   = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Network/privateDnsZones/privatelink.cognitiveservices.azure.com"
        ai_services = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Network/privateDnsZones/privatelink.services.ai.azure.com"
      }
    }
  }
}

override_data {
  target = data.azurerm_resources.runtime_identity
  values = {
    resources = [{ name = "runtime", id = "x", type = "Microsoft.ManagedIdentity/userAssignedIdentities", location = "swedencentral", tags = {} }]
  }
}

variables {
  environment              = jsondecode(file("../../environments/int/int.tfvars.json")).environment
  state                    = jsondecode(file("../../environments/int/int.tfvars.json")).state
  management_signin_secret = "mock-signin" # pragma: allowlist secret
  app_environment          = jsondecode(file("../../environments/int/int.tfvars.json")).app_environment
  dev_app_environment = merge(
    { for key, value in jsondecode(file("../../environments/int/int.tfvars.json")).app_environment :
      key => value if !contains(["evaluation", "synthetic_evaluation", "recordings"], key)
    },
    {
      application = merge(jsondecode(file("../../environments/int/int.tfvars.json")).app_environment.application, {
        management_shell = "legacy"
        shell_v2         = null
      })
    }
  )
}

run "evaluation_omitted" {
  command = plan
  variables {
    app_environment = { for key, value in var.app_environment : key => value if key != "evaluation" }
  }
  assert {
    condition = (
      length(module.evaluation_storage) == 0 && length(module.evaluation_endpoint) == 0 &&
      length(output.environment_manifest.private_endpoints) == 3 &&
      output.environment_manifest.recordings == null
    )
    error_message = "No evaluation object means no evaluation resources."
  }
}

run "int_only_adds_empty_storage" {
  command = plan
  assert {
    condition = (
      length(module.evaluation_storage) == 1 && length(module.evaluation_endpoint) == 1 &&
      length(output.environment_manifest.private_endpoints) == 4 &&
      output.environment_manifest.recordings == null &&
      toset(output.environment_manifest.vault_secret_names) == toset(["management-signin-secret", "permit-private-key"])
    )
    error_message = "The only manifest addition is a private Blob endpoint."
  }
  assert {
    condition = alltrue([
      for name in concat(keys(module.runtime_app.settings), keys(module.management_app.settings), tolist(module.management_app.secret_setting_names)) :
      !strcontains(name, "EVALUATION") && !strcontains(name, "RECORDING")
    ])
    error_message = "Selecting storage must not bind an application or enable recording."
  }
}

# Compare the independent plans in memory in test_validate_environment.py.
run "repeat_selection" {
  command = plan
  assert {
    condition = (
      length(output.environment_manifest.private_endpoints) == 4 &&
      module.management_app.settings["CALLER_REVIEWED_FINGERPRINT"] == var.app_environment.application.reviewed_fingerprint
    )
    error_message = "Repeating the selection must not change the reviewed client or endpoints."
  }
}

run "selected_storage_apply" {
  command   = apply
  state_key = "evaluation-storage-repeat"
}

run "repeat_selection_after_apply" {
  command   = plan
  state_key = "evaluation-storage-repeat"
  assert {
    condition = (
      length(module.evaluation_storage) == 1 && length(module.evaluation_endpoint) == 1 &&
      length(output.environment_manifest.private_endpoints) == 4 &&
      output.environment_manifest.recordings == null
    )
    error_message = "The persisted selection must retain only the approved private evaluation storage."
  }
}

run "rollback_unapplied_selection" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { evaluation = null })
  }
  assert {
    condition = (
      length(module.evaluation_storage) == 0 && length(module.evaluation_endpoint) == 0 &&
      length(output.environment_manifest.private_endpoints) == 3
    )
    error_message = "Null must restore the original configuration before provisioning."
  }
}

# Keep generated mock fields out of the independent graph comparisons above.
run "append_only_endpoint" {
  command = plan
  override_resource {
    target          = module.data_store_endpoint.azurerm_private_endpoint.this
    override_during = plan
    values          = { id = "test-cosmos" }
  }
  override_resource {
    target          = module.secret_store_endpoint.azurerm_private_endpoint.this
    override_during = plan
    values          = { id = "test-vault" }
  }
  override_resource {
    target          = module.model_endpoint.azurerm_private_endpoint.this
    override_during = plan
    values          = { id = "test-model" }
  }
  override_resource {
    target          = module.evaluation_endpoint[0].azurerm_private_endpoint.this
    override_during = plan
    values          = { id = "test-evaluation" }
  }
  assert {
    condition     = output.environment_manifest.private_endpoints == ["test-cosmos", "test-vault", "test-model", "test-evaluation"]
    error_message = "Append only the new Blob endpoint without replacing or reordering any original endpoint."
  }
}

run "reject_empty_selection" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { evaluation = {} })
  }
  expect_failures = [var.app_environment]
}

run "reject_numeric_account" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { evaluation = { storage_account = 123 } })
  }
  expect_failures = [var.app_environment]
}

run "reject_state_account" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { evaluation = { storage_account = var.state.storage_account_name } })
  }
  expect_failures = [var.app_environment]
}

run "reject_other_region" {
  command = plan
  variables {
    environment = merge(var.environment, { location = "eastus2" })
  }
  expect_failures = [var.app_environment]
}

run "dev_without_evaluation" {
  command = plan
  variables {
    environment     = merge(var.environment, { name = "dev" })
    app_environment = var.dev_app_environment
  }
}

run "reject_non_int_environment" {
  command = plan
  variables {
    environment = merge(var.environment, { name = "dev" })
    app_environment = merge(var.dev_app_environment, {
      evaluation = { storage_account = var.app_environment.evaluation.storage_account }
    })
  }
  expect_failures = [var.app_environment]
}

run "reject_stale_activation" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      evaluation = merge(var.app_environment.evaluation, { image_digest = "sha256:${sha256("obsolete")}", bind_management = true })
    })
  }
  expect_failures = [var.app_environment]
}

run "reject_old_workload_fields" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      evaluation = merge(var.app_environment.evaluation, { bind_management = false })
    })
  }
  expect_failures = [var.app_environment]
}

run "reject_shared_recording_account" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      recordings = { account_name = var.app_environment.evaluation.storage_account }
    })
  }
  expect_failures = [var.app_environment]
}

# The switch. test_validate_environment.py compares these plans address by address.
run "switched_off_explicitly" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      evaluation = merge(var.app_environment.evaluation, { enabled = false })
    })
  }
  assert {
    condition     = length(azurerm_role_assignment.evaluation) == 0 && !contains(keys(module.management_app.settings), "CALLER_EVALUATION_STORAGE")
    error_message = "False must be the same as no value: storage without access and without the setting."
  }
}

run "switch_on_after_apply" {
  command   = plan
  state_key = "evaluation-storage-repeat"
  variables {
    app_environment = merge(var.app_environment, {
      evaluation = merge(var.app_environment.evaluation, { enabled = true })
    })
  }
  assert {
    condition = (
      length(azurerm_role_assignment.evaluation) == 1 &&
      azurerm_role_assignment.evaluation[0].role_definition_name == "Storage Blob Data Contributor" &&
      azurerm_role_assignment.evaluation[0].principal_id == module.management_identity.principal_id &&
      azurerm_role_assignment.evaluation[0].principal_type == "ServicePrincipal" &&
      azurerm_role_assignment.evaluation[0].scope == "${module.evaluation_storage[0].id}/blobServices/default/containers/evaluation"
    )
    error_message = "Only the console may use the Blob container, and nothing else in the account."
  }
  assert {
    condition     = module.management_app.settings["CALLER_EVALUATION_STORAGE"] == "https://${var.app_environment.evaluation.storage_account}.blob.core.windows.net"
    error_message = "The console must get the address of the evaluation account."
  }
  assert {
    condition     = !anytrue([for name in keys(module.runtime_app.settings) : strcontains(name, "EVALUATION")])
    error_message = "The runtime must not get the setting."
  }
}

run "switched_on_apply" {
  command   = apply
  state_key = "evaluation-storage-repeat"
  variables {
    app_environment = merge(var.app_environment, {
      evaluation = merge(var.app_environment.evaluation, { enabled = true })
    })
  }
}

run "switch_off_after_apply" {
  command   = plan
  state_key = "evaluation-storage-repeat"
  assert {
    condition = (
      length(module.evaluation_storage) == 1 && length(module.evaluation_endpoint) == 1 &&
      length(azurerm_role_assignment.evaluation) == 0 &&
      !contains(keys(module.management_app.settings), "CALLER_EVALUATION_STORAGE")
    )
    error_message = "Switching off must take the access and the setting and keep the storage."
  }
}

run "reject_null_switch" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { evaluation = merge(var.app_environment.evaluation, { enabled = null }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_text_switch" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { evaluation = merge(var.app_environment.evaluation, { enabled = "true" }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_numeric_switch" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { evaluation = merge(var.app_environment.evaluation, { enabled = 1 }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_switch_without_account" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { evaluation = { enabled = true } })
  }
  expect_failures = [var.app_environment]
}

run "reject_unknown_key_beside_the_switch" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { evaluation = merge(var.app_environment.evaluation, { enabled = true, allow_real = true }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_switch_outside_int" {
  command = plan
  variables {
    environment = merge(var.environment, { name = "dev" })
    app_environment = merge(var.dev_app_environment, {
      evaluation = { storage_account = var.app_environment.evaluation.storage_account, enabled = true }
    })
  }
  expect_failures = [var.app_environment]
}
