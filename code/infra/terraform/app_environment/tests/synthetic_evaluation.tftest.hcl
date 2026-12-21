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
    mode          = "enabled"
    region        = "swedencentral"
    capacity      = 2
    language_tier = "S0"
    names         = { model = "fixture-model", language = "fixture-language", job = "fixture-job", controller = "fixture-control", storage = "fixturestorage" }
    release = {
      repository_id   = 1430241032
      pr              = 100
      review_id       = 101
      workflow        = ".github/workflows/synthetic-evaluation.yml"
      control_sha     = "cccccccccccccccccccccccccccccccccccccccc"
      run_id          = 103
      attempt         = 1
      artifact_id     = 104
      checksum        = "sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
      scan            = "passed"
      source_sha      = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      digest          = "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
      profile         = "smoke"
      fixture_hash    = "63d920904e8cd55ffaf6ea3d5af310ed21eaa61eafc3317234905aaf9ae45e8f" # pragma: allowlist secret (public fixture.json SHA-256)
      image           = "ghcr.io/perfectthymetech/allegro/synthetic-evaluation"
      model_version   = "2026-09-22"
      expected_counts = { cases = 1, checks = 3 }
      expected_calls  = { model = 1, detection = 1, pii = 1 }
    }
    sizing = {
      workloads = {
        ci = {
          r       = 2, k = 1000, d = 4, p = 6, concurrency = 1, time_budget = 120
          maxima  = { input_tokens = 500, output_tokens = 500, context_tokens = 1000, documents = 1, document_chars = 200, request_bytes = 1000, burst_per_second = 1, seconds_per_case = 20, detection_per_case = 2, pii_per_case = 3 }
          sources = [{ observed = formatdate("YYYY-MM-DD", timestamp()), ref = "fixture-ci" }]
        }
        application = {
          r       = 3, k = 2000, d = 3, p = 3, concurrency = 1, time_budget = 120
          maxima  = { input_tokens = 1000, output_tokens = 1000, context_tokens = 2000, documents = 1, document_chars = 200, request_bytes = 1000, burst_per_second = 1, seconds_per_case = 20, detection_per_case = 1, pii_per_case = 1 }
          sources = [{ observed = formatdate("YYYY-MM-DD", timestamp()), ref = "fixture-app" }]
        }
      }
      reserve       = { rpm = 1, tpm = 1000, detection_rpm = 1, pii_rpm = 1, requests_per_second = 1, tokens_per_second = 1000, detection_per_second = 1, pii_per_second = 1 }
      fingerprint   = "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
      schedule      = { model_calls = 1, approval_seconds = 300, queue_seconds = 60, startup_seconds = 60, verification_seconds = 30, cancellation_margin_seconds = 30, evaluation_seconds = 120, backlog_cases = 3, backlog_drain_seconds = 60 }
      prices        = { observed = formatdate("YYYY-MM-DD", timestamp()), currency = "USD", per_thousand_tokens = 0.01, per_language_transaction = 0.01, per_cpu_second = 0.001, per_gib_second = 0.001, control_per_run = 0.01, telemetry_per_run = 0.01, standing_per_hour = 0.5 }
      cost_controls = { cpu = 0.5, memory_gib = 1, replicas = 1, timeout_seconds = 1800, planned_run = 0.38, residual_per_hour = 5.9, alert_threshold = 10, period_hours = 24, currency = "USD", recipient = "owner@example.invalid", escalation = "escalation@example.invalid" }
    }
    evidence = [for category, payload in {
      model = {
        subscription_id = "00000000-0000-4000-8000-000000000002", eligibility = "fixture-eligibility", deployment = "gpt-6-luna", version = "2026-09-22", sku = "GlobalStandard"
        rpm             = 6, tpm = 9000, rpm_per_unit = 3, tpm_per_unit = 5000, requests_per_second = 3, tokens_per_second = 4000, input_tokens = 1000, output_tokens = 1000, context_tokens = 2000
      }
      language         = { availability = "fixture-language", tier = "S0", language = "en", detection_rpm = 8, pii_rpm = 10, detection_per_second = 3, pii_per_second = 3, documents = 1, document_chars = 200, request_bytes = 1000 }
      network_identity = { model_private_endpoint = "fixture-model", language_private_endpoint = "fixture-language", private_dns = "fixture-dns", managed_identities = "fixture-roles" }
      handling         = { data_use = "fixture-use", provider_access = "fixture-access", monitoring = "fixture-monitoring", retention = "fixture-retention", deletion = "fixture-deletion", regional_processing_and_storage = "swedencentral", global_processing = "inference-only" }
      sizing           = "fixture-calculation"
      } : {
      category = category, owner = "fixture", observed = formatdate("YYYY-MM-DD", timestamp()), value_or_ref = payload
    }]
  }
  control = {
    run_control_sha = "9999999999999999999999999999999999999999"
    digest          = "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
    api_client_id   = "00000000-0000-4000-8000-000000000040"
    owner_id        = "101"
    source_sha      = "dddddddddddddddddddddddddddddddddddddddd"
    reviewers       = [103]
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

run "synthetic_evaluation_is_off_when_omitted" {
  command = plan

  assert {
    condition     = local.evaluation_services == null && output.evaluation_services == null && length(azurerm_cognitive_account.synthetic) == 0 && length(azurerm_role_assignment.synthetic) == 0
    error_message = "Omission must create no evaluation allocation, grants or service output."
  }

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

run "invalid_mode_refused" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = { mode = "invalid" } })
  }
  expect_failures = [var.app_environment]
}

run "existing_omitted_state" {
  command   = apply
  state_key = "disabled"
  assert {
    condition     = output.evaluation_services == null && length(azurerm_role_assignment.synthetic) == 0
    error_message = "The existing ordinary deployment must have no synthetic services or access."
  }
}

run "upgrade_to_explicit_off" {
  command   = apply
  state_key = "disabled"
  variables {
    app_environment = merge(var.app_environment, { synthetic_evaluation = { mode = "off" } })
  }
  assert {
    condition = (
      output.environment_manifest == run.existing_omitted_state.environment_manifest &&
      output.workload_identity_client_ids == run.existing_omitted_state.workload_identity_client_ids &&
      output.evaluation_services == null && length(terraform_data.synthetic) == 0 &&
      length(azurerm_cognitive_account.synthetic) == 0 && length(azurerm_cognitive_deployment.synthetic) == 0 &&
      length(azurerm_role_assignment.synthetic) == 0 && length(azurerm_role_definition.synthetic) == 0 &&
      length(module.synthetic_identity) == 0 && length(azurerm_federated_identity_credential.synthetic) == 0 &&
      length(module.synthetic_endpoint) == 0 && length(module.synthetic_blob_endpoint) == 0 &&
      length(azapi_resource.synthetic_storage) == 0 && length(azapi_resource.synthetic_container) == 0 &&
      length(azurerm_container_app.synthetic) == 0 && length(azurerm_container_app_job.synthetic) == 0 &&
      length(azurerm_monitor_scheduled_query_rules_alert_v2.synthetic) == 0
    )
    error_message = "Explicit off must preserve the ordinary deployment without adding resources, access or alerts."
  }
}

run "rollback_to_omitted" {
  command   = plan
  state_key = "disabled"
  assert {
    condition = (
      var.app_environment.synthetic_evaluation == null && output.evaluation_services == null &&
      output.environment_manifest == run.existing_omitted_state.environment_manifest &&
      output.workload_identity_client_ids == run.upgrade_to_explicit_off.workload_identity_client_ids &&
      length(azurerm_role_assignment.synthetic) == 0 && length(module.synthetic_identity) == 0 &&
      length(azurerm_cognitive_account.synthetic) == 0 && length(azurerm_container_app_job.synthetic) == 0
    )
    error_message = "Removing the off setting must not replace applications, change access or expose services."
  }
}

run "isolated_allocation" {
  command = plan

  assert {
    condition = (
      local.evaluation.sizing.workloads.application.r == 3 &&
      local.evaluation.sizing.reserve.tpm == 1000 && local.evaluation.sizing.prices.per_cpu_second == 0.001 &&
      local.evaluation.sizing.schedule.backlog_cases == 3 &&
      one([for item in local.evaluation.evidence : item.value_or_ref.tpm if item.category == "model"]) == 9000 &&
      !contains(keys(jsondecode(local.control_settings.COST_CONTROLS)), "recipient") &&
      !contains(keys(jsondecode(local.supervisor_settings.WORKLOAD_LIMITS)), "sources")
    )
    error_message = "Validate joint inputs in the root without copying owner contacts or evidence into the containers."
  }

  override_resource {
    target          = azurerm_cognitive_account.synthetic["model"]
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.CognitiveServices/accounts/fixture-model"
    }
  }

  override_resource {
    target          = azurerm_cognitive_account.synthetic["language"]
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.CognitiveServices/accounts/fixture-language"
    }
  }

  # Read the same local value a future #252 consumer uses without creating a consumer or grant.
  assert {
    condition = (
      local.evaluation_services == {
        model_account_id    = azurerm_cognitive_account.synthetic["model"].id
        model_endpoint      = "https://${azurerm_cognitive_account.synthetic["model"].custom_subdomain_name}.openai.azure.com"
        deployment          = one(azurerm_cognitive_deployment.synthetic).name
        model_version       = one(azurerm_cognitive_deployment.synthetic).model[0].version
        language_account_id = azurerm_cognitive_account.synthetic["language"].id
        language_endpoint   = "https://${azurerm_cognitive_account.synthetic["language"].custom_subdomain_name}.cognitiveservices.azure.com"
      } &&
      output.evaluation_services == local.evaluation_services &&
      length(azurerm_cognitive_account.synthetic) == 2 &&
      one(azurerm_cognitive_deployment.synthetic).cognitive_account_id == local.evaluation_services.model_account_id &&
      alltrue([for name in ["model", "language"] :
        azurerm_role_assignment.synthetic[name].scope == local.evaluation_services["${name}_account_id"] &&
        azurerm_role_assignment.synthetic[name].principal_id == module.synthetic_identity["job"].principal_id
      ])
    )
    error_message = "A read-only consumer must see exactly the six fields of the single allocation, with service access limited to its job."
  }

  override_module {
    target          = module.synthetic_endpoint["model"]
    override_during = plan
    outputs = {
      private_ip_address = "10.0.0.4"
      private_dns_zone_configs = [
        {
          private_dns_zone_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/privateDnsZones/privatelink.cognitiveservices.azure.com"
          record_sets         = [{ name = "fixture-model", type = "A", ip_addresses = ["10.0.0.4"] }]
        },
        {
          private_dns_zone_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/privateDnsZones/privatelink.openai.azure.com"
          record_sets = [
            { name = "another-model", type = "A", ip_addresses = ["10.0.0.5"] },
            { name = "fixture-model", type = "A", ip_addresses = ["10.0.0.6"] }
          ]
        }
      ]
    }
  }

  assert {
    condition     = local.supervisor_settings.MODEL_PRIVATE_IP == "10.0.0.6"
    error_message = "Pin the exact model A record in the OpenAI zone, not the first NIC address."
  }

  override_module {
    target          = module.synthetic_identity["job"]
    override_during = plan
    outputs = {
      id           = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-fixture-job"
      principal_id = "00000000-0000-4000-8000-000000000051"
      client_id    = "00000000-0000-4000-8000-000000000052"
    }
  }

  override_module {
    target          = module.synthetic_identity["controller"]
    override_during = plan
    outputs = {
      id           = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-fixture-controller"
      principal_id = "00000000-0000-4000-8000-000000000053"
      client_id    = "00000000-0000-4000-8000-000000000054"
    }
  }

  override_module {
    target          = module.monitoring
    override_during = plan
    outputs = {
      workspace_name  = "log-test"
      workspace_id    = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.OperationalInsights/workspaces/log-test"
      action_group_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps/providers/Microsoft.Insights/actionGroups/ag-test"
    }
  }

  variables {
    environment     = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation, synthetic_controller = var.control })
  }

  assert {
    condition = (
      length(azurerm_cognitive_deployment.synthetic) == 1 &&
      azurerm_cognitive_deployment.synthetic[0].model[0].name == "gpt-6-luna" &&
      azurerm_cognitive_deployment.synthetic[0].model[0].version == "2026-09-22" &&
      azurerm_cognitive_deployment.synthetic[0].version_upgrade_option == "NoAutoUpgrade" &&
      azurerm_cognitive_deployment.synthetic[0].sku[0].name == "GlobalStandard" &&
      azurerm_cognitive_deployment.synthetic[0].sku[0].capacity == 2 &&
      azurerm_cognitive_account.synthetic["model"].kind == "AIServices" &&
      azurerm_cognitive_account.synthetic["language"].kind == "TextAnalytics" &&
      alltrue([for account in azurerm_cognitive_account.synthetic :
        !account.public_network_access_enabled && !account.local_auth_enabled &&
        account.network_acls[0].default_action == "Deny" && account.location == "swedencentral" &&
        account.name != module.model_access.name
      ])
    )
    error_message = "Only the pinned allocation and independent private Language service are allowed."
  }

  assert {
    condition = (
      length(module.synthetic_endpoint) == 2 &&
      toset(local.synthetic_zones.model) == toset([local.zones.openai, local.zones.cognitive, local.zones.ai_services]) &&
      toset(local.synthetic_zones.language) == toset([local.zones.cognitive]) &&
      output.evaluation_services.model_endpoint == "https://fixture-model.openai.azure.com" &&
      output.evaluation_services.language_endpoint == "https://fixture-language.cognitiveservices.azure.com" &&
      output.evaluation_services.model_version == "2026-09-22" &&
      output.evaluation_services.deployment == "gpt-6-luna" &&
      output.environment_manifest.container_apps.runtime.name == "ca-test-runtime" &&
      output.environment_manifest.container_apps.management.name == "ca-test-management" &&
      module.monitoring.workspace_name == "log-test" &&
      toset(keys(module.synthetic_identity)) == toset(["job", "controller", "dispatch"]) &&
      toset(keys(azurerm_role_assignment.synthetic)) == toset(["model", "language", "job", "state"])
    )
    error_message = "Reuse regional DNS and monitoring, expose only evaluation services and never grant app store access."
  }

  assert {
    condition = alltrue([for job in azurerm_container_app_job.synthetic : (
      job.replica_retry_limit == 0 && job.replica_timeout_in_seconds == 1800 &&
      job.manual_trigger_config[0].parallelism == 1 && job.manual_trigger_config[0].replica_completion_count == 1 &&
      length(job.event_trigger_config) + length(job.schedule_trigger_config) + length(job.secret) == 0 &&
      length(job.template[0].container) == 1 && length(job.template[0].init_container) + length(job.template[0].volume) == 0 &&
      job.template[0].container[0].image == "${var.evaluation.release.image}@${var.evaluation.release.digest}" &&
      job.template[0].container[0].cpu == 0.5 && job.template[0].container[0].memory == "1Gi" &&
      job.template[0].container[0].command[0] == "python" && job.template[0].container[0].command[2] == "synthetic_evaluation.supervisor"
    )]) && length(azurerm_container_app_job.synthetic) == 1
    error_message = "Only a single, manual, bounded, ingress-free supervisor job can run."
  }

  assert {
    condition = (
      azurerm_container_app.synthetic[0].template[0].container[0].image == "ghcr.io/perfectthymetech/allegro/synthetic-control@${var.control.digest}" &&
      azurerm_container_app.synthetic[0].template[0].max_replicas == 1 &&
      azurerm_container_app.synthetic[0].ingress[0].external_enabled && !azurerm_container_app.synthetic[0].ingress[0].allow_insecure_connections &&
      local.control_settings["ADMISSION"] == "frozen" &&
      local.control_settings["RUN_CONTROL_SHA"] == var.control.run_control_sha &&
      jsondecode(local.control_settings.RELEASE).control_sha == var.evaluation.release.control_sha &&
      local.control_settings["REPOSITORY_OWNER"] == var.control.owner_id &&
      jsondecode(local.supervisor_settings["SCHEDULE"]).startup_seconds == 60 &&
      jsondecode(local.supervisor_settings["WORKLOAD_LIMITS"]).concurrency == 1 &&
      azapi_resource.synthetic_storage[0].body.properties.publicNetworkAccess == "Disabled" &&
      !azapi_resource.synthetic_storage[0].body.properties.allowSharedKeyAccess &&
      azapi_resource.synthetic_container[0].body.properties.publicAccess == "None" &&
      length(module.synthetic_blob_endpoint) == 1 &&
      azurerm_federated_identity_credential.synthetic[0].subject == "repo:PerfectThymeTech@101/allegro@1430241032:environment:int-evaluation"
    )
    error_message = "Only the independently promoted controller has HTTPS ingress; its regional state is private and admission starts frozen."
  }

  assert {
    condition = (
      local.synthetic_principals == { job = "controller", state = "controller", model = "job", language = "job" } &&
      one(azurerm_container_app_job.synthetic[0].identity[0].identity_ids) == module.synthetic_identity["job"].id &&
      one(azurerm_container_app.synthetic[0].identity[0].identity_ids) == module.synthetic_identity["controller"].id &&
      alltrue([for key, grant in azurerm_role_assignment.synthetic : grant.principal_id == module.synthetic_identity[local.synthetic_principals[key]].principal_id]) &&
      toset(azurerm_role_definition.synthetic["job"].permissions[0].actions) == toset([
        "Microsoft.App/jobs/read", "Microsoft.App/jobs/start/action", "Microsoft.App/jobs/execution/read", "Microsoft.App/jobs/stop/execution/action"
      ]) &&
      toset(azurerm_role_definition.synthetic["state"].permissions[0].data_actions) == toset([
        "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/read", "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/write"
      ]) &&
      one(azurerm_role_definition.synthetic["model"].permissions[0].data_actions) == "Microsoft.CognitiveServices/accounts/OpenAI/deployments/chat/completions/action" &&
      one(azurerm_role_definition.synthetic["language"].permissions[0].data_actions) == "Microsoft.CognitiveServices/accounts/Language/analyze-text/action" &&
      alltrue([for name, role in azurerm_role_definition.synthetic :
        length(name == "job" ? role.permissions[0].data_actions : role.permissions[0].actions) == 0
      ])
    )
    error_message = "Never grant the dispatch principal ARM actions, stop-all, wildcard rights or provider/store access."
  }

  assert {
    condition = (
      toset(keys(azurerm_monitor_scheduled_query_rules_alert_v2.synthetic)) == toset(["failure", "latency", "dependency", "saturation", "cost", "quarantine", "missing"]) &&
      alltrue([for rule in azurerm_monitor_scheduled_query_rules_alert_v2.synthetic :
        rule.location == "swedencentral" && one(rule.action[0].action_groups) == module.monitoring.action_group_id &&
        one(rule.scopes) == module.monitoring.workspace_id &&
        strcontains(rule.criteria[0].query, "execution_ref") &&
        strcontains(rule.criteria[0].query, "ContainerAppName_s == 'fixture-control'") &&
        endswith(trimspace(rule.criteria[0].query), "summarize Count = count() by execution_ref")
      ]) &&
      strcontains(local.synthetic_signals.cost, ">= 10") &&
      strcontains(local.synthetic_signals.latency, "1500") &&
      strcontains(local.synthetic_signals.dependency, "throttled") &&
      strcontains(local.synthetic_signals.saturation, "signal.cpu_percent") &&
      strcontains(local.synthetic_signals.saturation, "signal.memory_percent") &&
      strcontains(local.synthetic_signals.quarantine, "quarantine") &&
      strcontains(local.synthetic_signals.missing, "where signal.service == 'synthetic-controller' and ContainerAppName_s == 'fixture-control'") &&
      strcontains(local.synthetic_signals.missing, "deadline = minif(tolong(signal.deadline_unix), event == 'admitted')") &&
      strcontains(local.synthetic_signals.missing, "completed = countif(event == 'completed') by execution_ref") &&
      strcontains(local.synthetic_signals.missing, "unixtime_seconds_todatetime(deadline) <= now() and completed == 0")
    )
    error_message = "Regional execution-correlated telemetry must alert the existing action group."
  }
}

run "reject_ambiguous_model_address" {
  command = plan

  variables {
    environment     = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation, synthetic_controller = var.control })
  }

  override_module {
    target          = module.synthetic_endpoint["model"]
    override_during = plan
    outputs = {
      private_ip_address = "10.0.0.4"
      private_dns_zone_configs = [{
        private_dns_zone_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-network/providers/Microsoft.Network/privateDnsZones/privatelink.openai.azure.com"
        record_sets         = [{ name = "fixture-model", type = "A", ip_addresses = ["10.0.0.4", "10.0.0.6"] }]
      }]
    }
  }

  expect_failures = [azurerm_container_app_job.synthetic[0]]
}

run "reject_reused_controller_image" {
  command = plan
  variables {
    environment     = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation, synthetic_controller = merge(var.control, { digest = var.evaluation.release.digest }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_zero_controller_source" {
  command = plan
  variables {
    environment     = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation, synthetic_controller = merge(var.control, { source_sha = "0000000000000000000000000000000000000000" }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_zero_release_source" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, { release = merge(var.evaluation.release, { source_sha = "0000000000000000000000000000000000000000" }) })
    })
  }
  expect_failures = [var.app_environment]
}

run "reject_zero_release_control" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, { release = merge(var.evaluation.release, { control_sha = "0000000000000000000000000000000000000000" }) })
    })
  }
  expect_failures = [var.app_environment]
}

run "reject_zero_run_control" {
  command = plan
  variables {
    environment     = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation, synthetic_controller = merge(var.control, { run_control_sha = "0000000000000000000000000000000000000000" }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_missing_run_control" {
  command = plan
  variables {
    environment     = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation, synthetic_controller = { for key, value in var.control : key => value if key != "run_control_sha" } })
  }
  expect_failures = [var.app_environment]
}

run "reject_invalid_controller_uuid" {
  command = plan
  variables {
    environment     = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation, synthetic_controller = merge(var.control, { api_client_id = "not-a-uuid" }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_deployment_audience" {
  command = plan
  variables {
    environment     = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation, synthetic_controller = merge(var.control, { api_client_id = var.environment.client_id }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_runtime_audience" {
  command = plan
  variables {
    environment     = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation, synthetic_controller = merge(var.control, { api_client_id = var.app_environment.identity.runtime_app_client_id }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_management_audience" {
  command = plan
  variables {
    environment     = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, { synthetic_evaluation = var.evaluation, synthetic_controller = merge(var.control, { api_client_id = var.app_environment.identity.management_app_client_id }) })
  }
  expect_failures = [var.app_environment]
}

run "reject_missing_evidence_payloads" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, {
        evidence = [for item in var.evaluation.evidence : { category = item.category, owner = item.owner, observed = item.observed }]
      })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "reject_catalogue_only" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, {
        evidence = [for item in var.evaluation.evidence : item.category == "model" ? merge(item, { value_or_ref = merge(item.value_or_ref, { eligibility = "catalogue" }) }) : item]
      })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "reject_ci_only_sizing" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, { sizing = merge(var.evaluation.sizing, { workloads = { ci = var.evaluation.sizing.workloads.ci } }) })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "reject_suite_profile" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, {
        release = merge(var.evaluation.release, { profile = "suite", expected_counts = { cases = 2, checks = 7 }, expected_calls = { model = 2, detection = 3, pii = 2 } })
        sizing  = merge(var.evaluation.sizing, { schedule = merge(var.evaluation.sizing.schedule, { model_calls = 2 }) })
      })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "reject_relabelled_smoke_profile" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, { release = merge(var.evaluation.release, { profile = "suite" }) })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "reject_substituted_smoke_counts" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, { release = merge(var.evaluation.release, { expected_counts = { cases = 2, checks = 7 } }) })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "reject_substituted_smoke_calls" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, { release = merge(var.evaluation.release, { expected_calls = { model = 1, detection = 3, pii = 1 } }) })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "reject_joint_overcommit" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, { sizing = merge(var.evaluation.sizing, {
        reserve = merge(var.evaluation.sizing.reserve, { tpm = 1001 })
      }) })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "reject_infeasible_backlog" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, { sizing = merge(var.evaluation.sizing, {
        schedule = merge(var.evaluation.sizing.schedule, { backlog_drain_seconds = 59 })
      }) })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "reject_underpriced_application_backlog" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, { sizing = merge(var.evaluation.sizing, {
        cost_controls = merge(var.evaluation.sizing.cost_controls, { planned_run = 0.379999 })
      }) })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "language_records_ci_1001" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, {
        evidence = concat(
          [for item in var.evaluation.evidence : item if item.category != "language"],
          [for item in var.evaluation.evidence : merge(item, {
            value_or_ref = merge(item.value_or_ref, { document_chars = 1001 })
          }) if item.category == "language"]
        ),
        sizing = merge(var.evaluation.sizing, {
          workloads = merge(var.evaluation.sizing.workloads, {
            ci = merge(var.evaluation.sizing.workloads.ci, {
              maxima = merge(var.evaluation.sizing.workloads.ci.maxima, { document_chars = 1001 })
            })
          })
          cost_controls = merge(var.evaluation.sizing.cost_controls, { planned_run = 0.43 })
        })
      })
    })
  }
  assert {
    condition     = local.cost_per_case.ci >= 0.11 && local.cost_per_case.ci <= 0.110001
    error_message = "CI document cost must round a 1,001-character text to two detection and PII records per call."
  }
}

run "reject_underpriced_run" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, { sizing = merge(var.evaluation.sizing, {
        prices = merge(var.evaluation.sizing.prices, { per_thousand_tokens = 1 })
      }) })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "reject_expired_evidence" {
  command = plan
  variables {
    environment = merge(var.environment, { public_access = { enabled = true, allowed_cidrs = ["192.0.2.1/32"] } })
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = merge(var.evaluation, {
        evidence = [for item in var.evaluation.evidence : merge(item, { observed = "2020-01-01" })]
      })
    })
  }
  expect_failures = [terraform_data.synthetic[0]]
}

run "retired_has_no_evaluation_resources" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      synthetic_controller = var.control
      synthetic_evaluation = { mode = "retire", release = var.evaluation.release }
    })
  }
  assert {
    condition = (
      output.evaluation_services == null && length(azurerm_container_app_job.synthetic) == 0 &&
      length(azurerm_container_app.synthetic) == 0 && length(azapi_resource.synthetic_storage) == 0 &&
      length(azurerm_monitor_scheduled_query_rules_alert_v2.synthetic) == 0 &&
      length(module.synthetic_identity) == 0 && length(azurerm_federated_identity_credential.synthetic) == 0
    )
    error_message = "Retirement must not plan any evaluation resources."
  }
}
