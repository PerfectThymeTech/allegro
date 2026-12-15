mock_provider "azurerm" {
  mock_data "azurerm_user_assigned_identity" {
    defaults = {
      id           = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-identity/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-test-runtime"
      client_id    = "00000000-0000-4000-8000-000000000020"
      principal_id = "00000000-0000-4000-8000-000000000021"
    }
  }
}

mock_provider "azapi" {}
mock_provider "tls" {}

override_data {
  target = data.azurerm_resources.runtime_identity
  values = {
    resources = [{ name = "id-test-runtime", id = "mock-runtime", type = "Microsoft.ManagedIdentity/userAssignedIdentities", location = "swedencentral", tags = {} }]
  }
}

override_data {
  target = data.terraform_remote_state.bootstrap
  values = {
    outputs = {
      network = {
        resource_group_name        = "rg-test-network"
        vnet_id                    = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/virtualNetworks/vnet-test"
        container_apps_subnet_id   = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/virtualNetworks/vnet-test/subnets/apps"
        private_endpoint_subnet_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/virtualNetworks/vnet-test/subnets/endpoints"
        network_security_group_id  = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/networkSecurityGroups/nsg-test"
        route_table_id             = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/routeTables/rt-test"
      }
      private_dns_zone_ids = {
        cosmos      = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/privateDnsZones/privatelink.documents.azure.com"
        vault       = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/privateDnsZones/privatelink.vaultcore.azure.net"
        openai      = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/privateDnsZones/privatelink.openai.azure.com"
        cognitive   = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/privateDnsZones/privatelink.cognitiveservices.azure.com"
        ai_services = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/privateDnsZones/privatelink.services.ai.azure.com"
      }
    }
  }
}

variables {
  management_signin_secret = "fixture" # pragma: allowlist secret
  environment = {
    name            = "int"
    tenant_id       = "00000000-0000-4000-8000-000000000001"
    subscription_id = "00000000-0000-4000-8000-000000000002"
    client_id       = "00000000-0000-4000-8000-000000000003"
    location        = "swedencentral"
    tags            = { owner = "test" }
  }
  state = { resource_group_name = "rg-test-state", storage_account_name = "teststate0001" }
  app_environment = {
    resource_group_name = "rg-test-apps"
    container_apps = {
      environment_name = "cae-test"
      runtime = {
        app_name = "ca-test-runtime"
        image    = { repository = "ghcr.io/perfectthymetech/allegro/runtime", tag = "sha-0000000000000000000000000000000000000000" }
      }
      management = {
        app_name = "ca-test-management"
        image    = { repository = "ghcr.io/perfectthymetech/allegro/management", tag = "sha-0000000000000000000000000000000000000000" }
      }
    }
    identity = {
      resource_group_name      = "rg-test-identity"
      management_app_client_id = "00000000-0000-4000-8000-000000000005"
      runtime_app_client_id    = "00000000-0000-4000-8000-000000000008"
      runtime_identity_name    = "id-test-runtime"
      roles                    = { editor = "Configuration.Manager", tester = "Configuration.Tester", runtime = "Runtime.Caller", management = "Management.Caller" }
      user_group_id            = "00000000-0000-4000-8000-000000000007"
    }
    model = {
      account_name = "aif-test-runtime"
      text         = { deployment = "gpt-6.2-sol", model = "gpt-6.2-sol", version = "2026-11-17", sku = "DataZoneStandard", capacity = 50 }
      live         = { deployment = "gpt-live-1", model = "gpt-live-1", version = "2026-09-10", sku = "GlobalStandard", capacity = 10 }
    }
    data_store = {
      name                    = "cosmos-test"
      configuration_audit_ttl = 86400
      call_session_ttl        = 86400
      call_audit_ttl          = 86400
    }
    secret_store = { name = "kv-test" }
    signing_key  = { key_id = "int-1" }
    application = {
      review_reference        = "fixture"
      reviewed_fingerprint    = "fixture"
      available_live_sessions = 5
      max_input_tokens        = 16384
      max_output_tokens       = 1024
      voice                   = "fixture"
      live_region             = "swedencentral"
    }
    monitoring = {
      workspace_name = "log-test"
      retention_days = 30
      daily_cap_gb   = 1
      action_group = {
        name            = "ag-test"
        short_name      = "test"
        email_receivers = { operations = "operations@example.invalid" }
      }
      alerts = {
        owner          = "test"
        runbook_url    = "https://example.invalid/runbook"
        http_5xx_count = 5
        restart_count  = 3
        cpu_percent    = 80
        memory_percent = 80
      }
    }
  }
}

run "synthetic_evaluation_is_off_when_omitted" {
  command = plan

  assert {
    condition     = lookup(var.app_environment, "synthetic_evaluation", null) == null
    error_message = "The existing application configuration must not opt into synthetic evaluation."
  }

  assert {
    condition = (
      toset(keys(output.environment_manifest.container_apps)) == toset(["management", "runtime"]) &&
      toset(keys(output.workload_identity_client_ids)) == toset(["management", "runtime"]) &&
      length(output.environment_manifest.private_endpoints) == 3
    )
    error_message = "Disabled evaluation must preserve the application, identity and endpoint baseline."
  }

  assert {
    condition = (
      module.model_access.name == var.app_environment.model.account_name &&
      module.model_access.text_deployment == var.app_environment.model.text.deployment &&
      module.model_access.live_deployment == var.app_environment.model.live.deployment
    )
    error_message = "The runtime model account and deployments must remain independent of evaluation."
  }
}
