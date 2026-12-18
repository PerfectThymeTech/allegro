mock_provider "azurerm" {}
mock_provider "azapi" {}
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

run "evaluation_omitted" {
  command = plan
  variables {
    app_environment = { for key, value in var.app_environment : key => value if key != "evaluation" }
  }
  assert {
    condition = (
      length(module.evaluation_storage) == 0 && length(module.evaluation_endpoint) == 0 &&
      length(output.environment_manifest.private_endpoints) == 3
    )
    error_message = "No evaluation object means no evaluation resources."
  }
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
