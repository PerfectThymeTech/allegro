mock_provider "azurerm" {
  source = "./tests/apply_mocks"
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
}

# test_validate_environment.py reads the actions of these plans.
run "neither" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = null })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = null })
    })
  }
}

run "storage_only" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = false })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = true })
    })
  }
}

run "both" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = true })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = true })
    })
  }
}

run "recording_only" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = true })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = false })
    })
  }
  expect_failures = [var.app_environment]
}

run "applied" {
  command   = apply
  state_key = "records"
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = true })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = true })
    })
  }
}

run "switched_off" {
  command   = plan
  state_key = "records"
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = false })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = true })
    })
  }
}

run "off_applied" {
  command   = apply
  state_key = "records"
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = false })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = true })
    })
  }
}

run "switched_on_again" {
  command   = plan
  state_key = "records"
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = true })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = true })
    })
  }
}

run "summaries_off_by_default" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = true })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = true })
    })
  }
  assert {
    condition     = module.runtime_app.settings["CALLER_SUMMARIES_ENABLED"] == "false"
    error_message = "Summaries must be off unless the environment file switches them on."
  }
}

run "summaries_on" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = true, summaries_enabled = true })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = true })
    })
  }
  assert {
    condition     = module.runtime_app.settings["CALLER_SUMMARIES_ENABLED"] == "true" && !contains(keys(module.management_app.settings), "CALLER_SUMMARIES_ENABLED")
    error_message = "Only the runtime gets the setting of the summaries."
  }
}

run "summaries_without_records" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = false, summaries_enabled = true })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = true })
    })
  }
  expect_failures = [var.app_environment]
}

run "longest_times" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { record_production_ttl = 7776000, record_test_ttl = 2592000 })
    })
  }
}

run "production_too_long" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { record_production_ttl = 7776001 })
    })
  }
  expect_failures = [var.app_environment]
}

run "production_zero" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { record_production_ttl = 0 })
    })
  }
  expect_failures = [var.app_environment]
}

run "production_fraction" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { record_production_ttl = 1.5 })
    })
  }
  expect_failures = [var.app_environment]
}

run "test_too_long" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { record_test_ttl = 2592001 })
    })
  }
  expect_failures = [var.app_environment]
}

run "test_zero" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { record_test_ttl = 0 })
    })
  }
  expect_failures = [var.app_environment]
}

run "test_fraction" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { record_test_ttl = 1.5 })
    })
  }
  expect_failures = [var.app_environment]
}
