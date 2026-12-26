mock_provider "azurerm" {
  # Mock applies need well-formed computed IDs for dependent resources. Leave
  # the application modules, role assignments and their inputs under test.
  mock_resource "azurerm_cosmosdb_account" {
    defaults = { id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.DocumentDB/databaseAccounts/cosmos-test" }
  }
  mock_resource "azurerm_log_analytics_workspace" {
    defaults = { id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.OperationalInsights/workspaces/log-test" }
  }
  mock_resource "azurerm_monitor_action_group" {
    defaults = { id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.Insights/actionGroups/ag-test" }
  }
  mock_resource "azurerm_key_vault" {
    defaults = {
      id        = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.KeyVault/vaults/kv-test"
      vault_uri = "https://kv-test.vault.azure.net/"
    }
  }
  mock_resource "azurerm_cognitive_account" {
    defaults = { id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.CognitiveServices/accounts/aif-test-runtime" }
  }
  mock_resource "azurerm_container_app_environment" {
    defaults = { id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.App/managedEnvironments/cae-test" }
  }
  mock_resource "azurerm_user_assigned_identity" {
    defaults = {
      id           = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-test-management"
      principal_id = "00000000-0000-4000-8000-000000000022"
      client_id    = "00000000-0000-4000-8000-000000000023"
    }
  }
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

override_resource {
  target = module.runtime_app.azurerm_container_app.this
  values = { id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.App/containerApps/ca-test-runtime" }
}

override_resource {
  target = module.management_app.azurerm_container_app.this
  values = { id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.App/containerApps/ca-test-management" }
}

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
        blob        = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/privateDnsZones/privatelink.blob.core.windows.net"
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
  evaluation = {
    names         = { model = "fixture-model", language = "fixture-language" }
    capacity      = 2
    language_tier = "S0"
    evidence = {
      model = {
        owner           = "platform-owner", observed = formatdate("YYYY-MM-DD", timestamp()), expiry = formatdate("YYYY-MM-DD", timeadd(timestamp(), "240h")), ref = "fixture-model"
        subscription_id = "00000000-0000-4000-8000-000000000002", deployment = "gpt-6-luna", version = "2026-09-22", sku = "GlobalStandard"
        rpm_per_unit    = 3, tpm_per_unit = 5000, quota_tpm = 10000
      }
      language = {
        owner = "platform-owner", observed = formatdate("YYYY-MM-DD", timestamp()), expiry = formatdate("YYYY-MM-DD", timeadd(timestamp(), "240h")), ref = "fixture-language"
        tier  = "S0", language = "en", detection_rpm = 8, pii_rpm = 10
      }
      network = { owner = "platform-owner", observed = formatdate("YYYY-MM-DD", timestamp()), expiry = formatdate("YYYY-MM-DD", timeadd(timestamp(), "240h")), ref = "fixture-network" }
      handling = {
        owner             = "privacy-owner", observed = formatdate("YYYY-MM-DD", timestamp()), expiry = formatdate("YYYY-MM-DD", timeadd(timestamp(), "240h")), ref = "fixture-handling"
        processing_region = "swedencentral", global_processing = "inference-only"
      }
      sizing = {
        owner = "platform-owner", observed = formatdate("YYYY-MM-DD", timestamp()), expiry = formatdate("YYYY-MM-DD", timeadd(timestamp(), "240h")), ref = "fixture-sizing"
        rpm   = 6, tpm = 10000, detection_rpm = 8, pii_rpm = 10
      }
    }
  }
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

run "off_when_omitted" {
  command = plan

  assert {
    condition = (
      output.evaluation_services == null && length(terraform_data.synthetic_evidence) == 0 &&
      length(azurerm_cognitive_account.synthetic) == 0 && length(azurerm_cognitive_deployment.synthetic) == 0 &&
      length(module.synthetic_endpoint) == 0 && length(output.environment_manifest.private_endpoints) == 3
    )
    error_message = "Omission must create no evaluation resource, endpoint or output."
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

run "existing_omitted_state" {
  command   = apply
  state_key = "lifecycle"
}

run "provision_on_existing_state" {
  command   = apply
  state_key = "lifecycle"
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation })
  }

  assert {
    condition = (
      output.workload_identity_client_ids == run.existing_omitted_state.workload_identity_client_ids &&
      output.environment_manifest.container_apps == run.existing_omitted_state.environment_manifest.container_apps &&
      length(output.environment_manifest.private_endpoints) == 5 && output.evaluation_services != null
    )
    error_message = "Provisioning must add only the two evaluation endpoints and leave applications and identities unchanged."
  }
}

run "teardown_by_removal" {
  command   = apply
  state_key = "lifecycle"

  assert {
    condition = (
      output.environment_manifest == run.existing_omitted_state.environment_manifest &&
      output.workload_identity_client_ids == run.existing_omitted_state.workload_identity_client_ids &&
      output.evaluation_services == null && length(azurerm_cognitive_account.synthetic) == 0 &&
      length(azurerm_cognitive_deployment.synthetic) == 0 && length(module.synthetic_endpoint) == 0
    )
    error_message = "Removing synthetic_evaluation must return to the ordinary deployment."
  }
}

run "enabled_resources" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation })
  }

  assert {
    condition = (
      alltrue([for key, account in azurerm_cognitive_account.synthetic :
        !account.local_auth_enabled && !account.public_network_access_enabled &&
        account.network_acls[0].default_action == "Deny" && account.location == "swedencentral" &&
        account.custom_subdomain_name == var.evaluation.names[key]
      ]) && azurerm_cognitive_account.synthetic["model"].kind == "AIServices" &&
      azurerm_cognitive_account.synthetic["language"].kind == "TextAnalytics" &&
      azurerm_cognitive_account.synthetic["language"].sku_name == "S0"
    )
    error_message = "Both accounts must be private, keyless and in Sweden Central."
  }

  assert {
    condition = (
      length(azurerm_cognitive_deployment.synthetic) == 1 &&
      azurerm_cognitive_deployment.synthetic[0].model[0].name == "gpt-6-luna" &&
      azurerm_cognitive_deployment.synthetic[0].model[0].version == "2026-09-22" &&
      azurerm_cognitive_deployment.synthetic[0].version_upgrade_option == "NoAutoUpgrade" &&
      azurerm_cognitive_deployment.synthetic[0].sku[0].name == "GlobalStandard" &&
      azurerm_cognitive_deployment.synthetic[0].sku[0].capacity == 2
    )
    error_message = "The evaluation deployment must pin gpt-6-luna 2026-09-22 Global Standard without upgrades."
  }

  assert {
    condition = (
      toset(keys(module.synthetic_endpoint)) == toset(["model", "language"]) &&
      length(output.environment_manifest.private_endpoints) == 5 &&
      output.evaluation_services.model_endpoint == "https://fixture-model.openai.azure.com" &&
      output.evaluation_services.language_endpoint == "https://fixture-language.cognitiveservices.azure.com" &&
      output.evaluation_services.deployment == "gpt-6-luna" && output.evaluation_services.model_version == "2026-09-22"
    )
    error_message = "Both services must use private endpoints and expose only their coordinates."
  }

  assert {
    condition = (
      module.model_access.name == var.app_environment.model.account_name &&
      module.model_access.text_deployment == var.app_environment.model.text.deployment &&
      module.model_access.live_deployment == var.app_environment.model.live.deployment
    )
    error_message = "The runtime model allocation must remain separate."
  }
}

run "longest_label_accepted" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      names = { model = "m${join("", [for i in range(62) : "a"])}", language = "fixture-language" }
    }) })
  }
  assert {
    condition     = length(azurerm_cognitive_account.synthetic["model"].name) == 63
    error_message = "A 63-character account label must be accepted."
  }
}

run "reject_64_character_label" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      names = { model = "fixture-model", language = "l${join("", [for i in range(63) : "a"])}" }
    }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_shared_names" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      names = { model = "fixture-model", language = "fixture-model" }
    }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_runtime_model_name" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      names = { model = "aif-test-runtime", language = "fixture-language" }
    }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_other_environment" {
  command = plan
  variables {
    environment     = merge(var.environment, { name = "prd" })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation })
  }
  expect_failures = [var.app_environment]
}

run "reject_other_location" {
  command = plan
  variables {
    environment     = merge(var.environment, { location = "westeurope" })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation })
  }
  expect_failures = [var.app_environment]
}
run "reject_uppercase_name" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, { names = merge(var.evaluation.names, { model = "AIF-Evaluation" }) }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_dotted_name" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, { names = merge(var.evaluation.names, { model = "aif.evaluation" }) }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_other_tier" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, { language_tier = "F0" }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_fractional_capacity" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, { capacity = 1.5 }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_stale_evidence" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, {
        network = merge(var.evaluation.evidence.network, { observed = formatdate("YYYY-MM-DD", timeadd(timestamp(), "-768h")) })
      })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}

run "reject_expired_evidence" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, {
        handling = merge(var.evaluation.evidence.handling, { expiry = formatdate("YYYY-MM-DD", timeadd(timestamp(), "-48h")) })
      })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}

run "reject_catalogue_reference" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { model = merge(var.evaluation.evidence.model, { ref = "catalogue" }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}

run "reject_sizing_older_than_evidence" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, {
        sizing = merge(var.evaluation.evidence.sizing, { observed = formatdate("YYYY-MM-DD", timeadd(timestamp(), "-48h")) })
      })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}

run "reject_other_subscription" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, {
        model = merge(var.evaluation.evidence.model, { subscription_id = "00000000-0000-4000-8000-000000000099" })
      })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}

run "reject_global_storage" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, {
        handling = merge(var.evaluation.evidence.handling, { global_processing = "inference-and-storage" })
      })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}

run "reject_insufficient_model_capacity" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { sizing = merge(var.evaluation.evidence.sizing, { tpm = 10001 }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}

run "reject_insufficient_quota" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { model = merge(var.evaluation.evidence.model, { quota_tpm = 9999 }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}

run "reject_insufficient_language" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { sizing = merge(var.evaluation.evidence.sizing, { pii_rpm = 11 }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}

run "reject_future_evidence" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { network = merge(var.evaluation.evidence.network, { observed = formatdate("YYYY-MM-DD", timeadd(timestamp(), "48h")) }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}
run "reject_placeholder_owner" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { network = merge(var.evaluation.evidence.network, { owner = "tbd" }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}
run "reject_other_model_evidence_deployment" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { model = merge(var.evaluation.evidence.model, { deployment = "gpt-6.2-sol" }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}
run "reject_other_model_evidence_version" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { model = merge(var.evaluation.evidence.model, { version = "2026-11-17" }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}
run "reject_other_model_evidence_sku" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { model = merge(var.evaluation.evidence.model, { sku = "DataZoneStandard" }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}
run "reject_other_language_evidence_tier" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { language = merge(var.evaluation.evidence.language, { tier = "S" }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}
run "reject_other_language_evidence_language" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { language = merge(var.evaluation.evidence.language, { language = "de" }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}
run "reject_other_region" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { handling = merge(var.evaluation.evidence.handling, { processing_region = "westeurope" }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}
run "reject_unknown_evaluation_key" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, { capacty = 2 }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_unknown_evidence_key" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { model = merge(var.evaluation.evidence.model, { qouta_tpm = 10000 }) })
    }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_missing_evidence_field" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { network = { for key, value in var.evaluation.evidence.network : key => value if key != "ref" } })
    }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_text_capacity" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, { capacity = "2" }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_missing_evaluation_field" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = { for key, value in var.evaluation : key => value if key != "language_tier" } })
  }
  expect_failures = [var.app_environment]
}
run "reject_unknown_name" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, { names = merge(var.evaluation.names, { speech = "speech-test" }) }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_missing_name" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, { names = { model = var.evaluation.names.model } }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_numeric_name" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, { names = merge(var.evaluation.names, { language = 12345 }) }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_unknown_evidence_item" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { netwrok = var.evaluation.evidence.network })
    }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_missing_evidence_item" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = { for key, value in var.evaluation.evidence : key => value if key != "handling" }
    }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_text_evidence_item" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { network = "reviewed" })
    }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_text_evidence_quota" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { model = merge(var.evaluation.evidence.model, { quota_tpm = tostring(var.evaluation.evidence.model.quota_tpm) }) })
    }) })
  }
  expect_failures = [var.app_environment]
}
run "reject_suffixed_catalogue_owner" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { sizing = merge(var.evaluation.evidence.sizing, { owner = "Catalogue123" }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}
run "reject_suffixed_catalogue_reference" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { language = merge(var.evaluation.evidence.language, { ref = "CATALOG2" }) })
    }) })
  }
  expect_failures = [terraform_data.synthetic_evidence]
}
run "accept_non_catalogue_reference" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = merge(var.evaluation, {
      evidence = merge(var.evaluation.evidence, { model = merge(var.evaluation.evidence.model, { owner = "Catalyst-owner", ref = "cat-42" }) })
    }) })
  }
  assert {
    condition     = length(terraform_data.synthetic_evidence) == 1 && output.evaluation_services != null
    error_message = "A reference that only resembles the catalogue prefix must stay valid."
  }
}
