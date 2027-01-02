mock_provider "azurerm" {
  mock_data "azurerm_user_assigned_identity" {
    defaults = {
      id           = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-identity/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-caller-int-runtime"
      client_id    = "00000000-0000-4000-8000-000000000020"
      principal_id = "00000000-0000-4000-8000-000000000021"
    }
  }
}

mock_provider "azapi" {}
mock_provider "tls" {}

override_data {
  target = data.terraform_remote_state.bootstrap
  values = {
    outputs = {
      network = {
        resource_group_name        = "rg-caller-int-network"
        vnet_id                    = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/virtualNetworks/vnet-caller-int"
        container_apps_subnet_id   = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/virtualNetworks/vnet-caller-int/subnets/snet-container-apps"
        private_endpoint_subnet_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/virtualNetworks/vnet-caller-int/subnets/snet-private-endpoints"
        network_security_group_id  = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/networkSecurityGroups/nsg-vnet-caller-int"
        route_table_id             = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/routeTables/rt-vnet-caller-int"
      }
      private_dns_zone_ids = {
        blob        = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/privateDnsZones/privatelink.blob.core.windows.net"
        cosmos      = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/privateDnsZones/privatelink.documents.azure.com"
        vault       = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/privateDnsZones/privatelink.vaultcore.azure.net"
        openai      = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/privateDnsZones/privatelink.openai.azure.com"
        cognitive   = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/privateDnsZones/privatelink.cognitiveservices.azure.com"
        ai_services = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-network/providers/Microsoft.Network/privateDnsZones/privatelink.services.ai.azure.com"
      }
    }
  }
}

override_data {
  target = data.azurerm_resources.runtime_identity
  values = {
    resources = [{ name = "id-caller-int-runtime", id = "x", type = "Microsoft.ManagedIdentity/userAssignedIdentities", location = "swedencentral", tags = {} }]
  }
}

variables {
  management_signin_secret = "super-secret-signin-value" # pragma: allowlist secret

  environment = {
    name            = "int"
    tenant_id       = "00000000-0000-4000-8000-000000000001"
    subscription_id = "00000000-0000-4000-8000-000000000002"
    client_id       = "00000000-0000-4000-8000-000000000003"
    location        = "swedencentral"
    tags            = { owner = "platform-team", SecurityControl = "Ignore" }
    public_access   = { enabled = true, allowed_cidrs = ["0.0.0.0/0"] }
  }

  state = {
    resource_group_name  = "rg-caller-int-state"
    storage_account_name = "callerintstate0001"
  }

  app_environment = {
    resource_group_name = "rg-caller-int-apps"
    container_apps = {
      environment_name = "cae-caller-int"
      runtime = {
        app_name = "ca-caller-int-runtime"
        image    = { repository = "ghcr.io/perfectthymetech/allegro/runtime", tag = "sha-0000000000000000000000000000000000000000" }
      }
      management = {
        app_name = "ca-caller-int-management"
        image    = { repository = "ghcr.io/perfectthymetech/allegro/management", tag = "sha-0000000000000000000000000000000000000000" }
      }
    }
    identity = {
      resource_group_name      = "rg-caller-int-identity"
      management_app_client_id = "00000000-0000-4000-8000-000000000005"
      runtime_app_client_id    = "00000000-0000-4000-8000-000000000008"
      runtime_identity_name    = "id-caller-int-runtime"
      roles                    = { editor = "Configuration.Manager", tester = "Configuration.Tester", runtime = "Runtime.Caller", management = "Management.Caller" }
      user_group_id            = "00000000-0000-4000-8000-000000000007"
    }
    model = {
      account_name = "aif-caller-int"
      text         = { deployment = "gpt-6.2-sol", model = "gpt-6.2-sol", version = "2026-11-17", sku = "DataZoneStandard", capacity = 50 }
      live         = { deployment = "gpt-live-1", model = "gpt-live-1", version = "2026-09-10", sku = "GlobalStandard", capacity = 10 }
    }
    data_store = {
      name                    = "cosmos-caller-int"
      configuration_audit_ttl = 86400
      call_session_ttl        = 86400
      call_audit_ttl          = 86400
    }
    secret_store = { name = "kv-caller-int" }
    signing_key  = { key_id = "int-1" }
    application = {
      review_reference        = "int-live-review-1"
      reviewed_fingerprint    = "replace-after-review"
      available_live_sessions = 5
      max_input_tokens        = 16384
      max_output_tokens       = 1024
      voice                   = "replace-voice"
      live_region             = "swedencentral"
    }
    monitoring = {
      workspace_name = "log-caller-int"
      retention_days = 30
      daily_cap_gb   = 1
      action_group = {
        name            = "ag-caller-int"
        short_name      = "callerint"
        email_receivers = { operations = "operations@example.invalid" }
      }
      alerts = {
        owner          = "platform-team"
        runbook_url    = "https://example.invalid/docs/runbooks/monitoring.md"
        http_5xx_count = 5
        restart_count  = 3
        cpu_percent    = 80
        memory_percent = 80
      }
    }
  }
}

run "every_service_is_wired_with_the_configured_images" {
  command = plan

  assert {
    condition     = azurerm_resource_group.apps.tags == tomap({ owner = "platform-team", environment = "int" })
    error_message = "The objects of this root must not get the tag that the tenant removes again."
  }

  assert {
    condition = (
      output.environment_manifest.recordings == null &&
      length(azapi_resource.recordings) == 0 &&
      length(azapi_update_resource.recording_blobs) == 0 &&
      length(azapi_resource.recording_container) == 0 &&
      length(azapi_resource.recording_policy) == 0 &&
      length(module.recording_endpoint) == 0 &&
      length(output.environment_manifest.private_endpoints) == 3 &&
      length(azurerm_role_definition.recordings) == 0 &&
      length(azurerm_role_assignment.recordings) == 0 &&
      length(azurerm_monitor_diagnostic_setting.recordings) == 0 &&
      length(azurerm_monitor_scheduled_query_rules_alert_v2.recordings) == 0
    )
    error_message = "An unbound upgrade must add no storage, endpoint, grants or monitoring."
  }

  assert {
    condition = alltrue([
      for name in concat(keys(module.runtime_app.settings), keys(module.management_app.settings)) :
      !strcontains(name, "RECORDING")
    ])
    error_message = "Neither app may receive recording settings on an unbound upgrade."
  }

  assert {
    condition     = output.environment_manifest.container_apps.runtime.image == "sha-0000000000000000000000000000000000000000" && output.environment_manifest.container_apps.management.name == "ca-caller-int-management"
    error_message = "The manifest must describe the configured apps and images."
  }

  assert {
    condition     = output.environment_manifest.container_apps.runtime.min_replicas == 1 && output.environment_manifest.container_apps.runtime.max_replicas == 1
    error_message = "Exactly one replica per app."
  }

  assert {
    condition     = toset(output.environment_manifest.vault_secret_names) == toset(["management-signin-secret", "permit-private-key"])
    error_message = "Exactly the two approved secrets are stored."
  }
}

run "private_recordings_survive_disabled_capture" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { recordings = { account_name = "callerintrecordings" } })
  }

  assert {
    condition = (
      length(azurerm_monitor_scheduled_query_rules_alert_v2.recordings) == 5 &&
      alltrue([for alert in azurerm_monitor_scheduled_query_rules_alert_v2.recordings : alert.evaluation_frequency == "PT5M" && one(alert.criteria).threshold == 0])
    )
    error_message = "Alert on failed captures, lag, missed sweeps, stalled runs and unresolved audits even when capture is disabled."
  }

  assert {
    condition = (
      azurerm_monitor_scheduled_query_rules_alert_v2.recordings["pending"].window_duration == "PT15M" &&
      alltrue([for clause in [
        "eventName == 'recording.run_check' and reason == 'complete'",
        "stalled = toint(entry.stalled)",
        "arg_max(TimeGenerated, stalled)",
        "isnull(TimeGenerated) or TimeGenerated <= ago(5m) or stalled == 1"
      ] : strcontains(one(azurerm_monitor_scheduled_query_rules_alert_v2.recordings["pending"].criteria).query, clause)])
    )
    error_message = "Use the latest durable stall check, not request history, and fail closed on missing or stale checks."
  }

  assert {
    condition = (
      azapi_resource.recordings[0].location == var.environment.location &&
      azapi_resource.recordings[0].body.sku.name == "Standard_LRS" &&
      azapi_resource.recordings[0].body.kind == "StorageV2" &&
      azapi_resource.recordings[0].body.properties.accessTier == "Hot" &&
      azapi_resource.recordings[0].body.properties.publicNetworkAccess == "Disabled" &&
      azapi_resource.recordings[0].body.properties.minimumTlsVersion == "TLS1_2" &&
      azapi_resource.recordings[0].body.properties.supportsHttpsTrafficOnly &&
      !azapi_resource.recordings[0].body.properties.allowSharedKeyAccess &&
      !azapi_resource.recordings[0].body.properties.allowBlobPublicAccess &&
      !azapi_resource.recordings[0].body.properties.allowCrossTenantReplication &&
      azapi_resource.recording_container[0].body.properties.publicAccess == "None" &&
      length(module.recording_endpoint) == 1
    )
    error_message = "Use only private regional encrypted storage without keys or replication."
  }

  assert {
    condition = (
      !azapi_update_resource.recording_blobs[0].body.properties.isVersioningEnabled &&
      !azapi_update_resource.recording_blobs[0].body.properties.deleteRetentionPolicy.enabled &&
      !azapi_update_resource.recording_blobs[0].body.properties.containerDeleteRetentionPolicy.enabled &&
      !azapi_update_resource.recording_blobs[0].body.properties.changeFeed.enabled &&
      !azapi_update_resource.recording_blobs[0].body.properties.restorePolicy.enabled &&
      azapi_resource.recording_policy[0].body.properties.policy.rules[0].enabled &&
      azapi_resource.recording_policy[0].body.properties.policy.rules[0].definition.filters.blobTypes[0] == "appendBlob" &&
      azapi_resource.recording_policy[0].body.properties.policy.rules[0].definition.actions.baseBlob.delete.daysAfterCreationGreaterThan == 30 &&
      one(azurerm_monitor_diagnostic_setting.recordings[0].enabled_log).category == "StorageDelete"
    )
    error_message = "Erase append blobs by creation age, without surviving copies, and retain deletion evidence."
  }

  assert {
    condition = (
      length(azurerm_role_assignment.recordings) == 2 &&
      alltrue([for grant in azurerm_role_assignment.recordings : endswith(grant.scope, "/storageAccounts/callerintrecordings/blobServices/default/containers/recordings")]) &&
      toset(one(azurerm_role_definition.recordings["runtime"].permissions).data_actions) == toset(["Microsoft.Storage/storageAccounts/blobServices/containers/blobs/add/action"]) &&
      toset(one(azurerm_role_definition.recordings["management"].permissions).data_actions) == toset(["Microsoft.Storage/storageAccounts/blobServices/containers/blobs/read", "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/delete"]) &&
      alltrue([for role in azurerm_role_definition.recordings : length(one(role.permissions).actions) == 0])
    )
    error_message = "Grant only add, never write, to runtime and read/delete to management on the private container."
  }

  assert {
    condition     = module.runtime_app.settings["CALLER_TEST_RECORDING_ENABLED"] == "false" && module.management_app.settings["CALLER_RECORDING_ACCOUNT"] == "callerintrecordings" && !contains(keys(module.management_app.settings), "CALLER_TEST_RECORDING_ENABLED")
    error_message = "Capture defaults off independently of playback and cleanup."
  }
}

run "recording_requires_explicit_int_switch" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { recordings = { account_name = "callerintrecordings", enabled = true } })
  }
  assert {
    condition     = module.runtime_app.settings["CALLER_TEST_RECORDING_ENABLED"] == "true" && module.runtime_app.settings["CALLER_RECORDING_ENVIRONMENT"] == "int" && module.management_app.settings["CALLER_RECORDING_ENVIRONMENT"] == "int" && length(output.environment_manifest.private_endpoints) == 4 && output.environment_manifest.recordings.enabled && module.runtime_app.settings["CALLER_RECORDS_ENABLED"] == "false" && !contains(module.monitoring.alert_names, "alert-record-drops")
    error_message = "Bind both applications to int, expose the private endpoint, and enable only the backend."
  }
}

run "reject_recording_outside_int" {
  command = plan
  variables {
    environment     = merge(var.environment, { name = "prd" })
    app_environment = merge(var.app_environment, { recordings = { account_name = "callerprdrecordings", enabled = true } })
  }
  expect_failures = [var.app_environment]
}

run "only_management_receives_a_complete_shell_binding" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, {
        shell_v2 = {
          environment_name        = "Fixture environment"
          environment_description = "Isolated · test only"
          tenant_display_name     = "Fixture organization"
        }
      })
    })
  }
  assert {
    condition     = !contains(keys(module.management_app.settings), "CALLER_MANAGEMENT_SHELL")
    error_message = "Display settings alone must leave the legacy shell selected."
  }
  assert {
    condition = alltrue([for key, value in {
      CALLER_ENVIRONMENT_CODE        = "INT"
      CALLER_ENVIRONMENT_NAME        = "Fixture environment"
      CALLER_ENVIRONMENT_DESCRIPTION = "Isolated · test only"
      CALLER_TENANT_DISPLAY_NAME     = "Fixture organization"
    } : lookup(module.management_app.settings, key, null) == value && !contains(keys(module.runtime_app.settings), key)])
    error_message = "The display binding belongs only to management and uses the environment code."
  }
}

run "select_v2_for_int_management_only" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, {
        management_shell = "v2"
        shell_v2 = {
          environment_name        = "Fixture environment"
          environment_description = "Isolated · test only"
          tenant_display_name     = "Fixture organization"
        }
      })
    })
  }
  assert {
    condition = alltrue([for key, value in {
      CALLER_MANAGEMENT_SHELL        = "v2"
      CALLER_ENVIRONMENT_CODE        = "INT"
      CALLER_ENVIRONMENT_NAME        = "Fixture environment"
      CALLER_ENVIRONMENT_DESCRIPTION = "Isolated · test only"
      CALLER_TENANT_DISPLAY_NAME     = "Fixture organization"
    } : lookup(module.management_app.settings, key, null) == value && !contains(keys(module.runtime_app.settings), key)])
    error_message = "Only int management may receive the selector and complete display group."
  }
}

run "reject_v2_outside_int" {
  command = plan
  variables {
    environment = merge(var.environment, { name = "prd" })
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, {
        management_shell = "v2"
        shell_v2 = {
          environment_name        = "Fixture environment"
          environment_description = "Isolated · test only"
          tenant_display_name     = "Fixture organization"
        }
      })
    })
  }
  expect_failures = [var.app_environment]
}

run "reject_v2_without_display" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { management_shell = "v2" })
    })
  }
  expect_failures = [var.app_environment]
}

run "reject_unknown_shell" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { management_shell = "V2" })
    })
  }
  expect_failures = [var.app_environment]
}

run "reject_malformed_display_binding" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, {
        shell_v2 = {
          environment_name        = "Fixture environment"
          environment_description = "Two\nlines"
          tenant_display_name     = " "
        }
      })
    })
  }
  expect_failures = [var.app_environment]
}

run "notifications_are_off_without_a_value" {
  command = plan
  assert {
    condition     = !contains(keys(module.management_app.settings), "CALLER_NOTIFICATION_STORAGE")
    error_message = "Without the value, the console must not get the setting."
  }
}

run "notifications_switched_off_again" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      data_store = merge(var.app_environment.data_store, { notifications_enabled = false })
    })
  }
  assert {
    condition     = !contains(keys(module.management_app.settings), "CALLER_NOTIFICATION_STORAGE")
    error_message = "Switched off, the console must not get the setting."
  }
  assert {
    condition     = !contains(keys(module.management_app.settings), "CALLER_APPROVER_ROLE")
    error_message = "Without a role, the console must not get the setting."
  }
}

run "notifications_need_the_explicit_switch" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      data_store = merge(var.app_environment.data_store, { notifications_enabled = true })
    })
  }
  assert {
    condition = (
      module.management_app.settings["CALLER_NOTIFICATION_STORAGE"] == "enabled" &&
      !contains(keys(module.runtime_app.settings), "CALLER_NOTIFICATION_STORAGE")
    )
    error_message = "The switch must add one setting, and only to the console."
  }
}

run "a_named_approver_role_reaches_only_the_console" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      identity = merge(var.app_environment.identity, {
        roles = merge(var.app_environment.identity.roles, { approver = "Configuration.Approver" })
      })
    })
  }
  assert {
    condition = (
      module.management_app.settings["CALLER_APPROVER_ROLE"] == "Configuration.Approver" &&
      !contains(keys(module.management_app.settings), "CALLER_DRAFT_APPROVAL") &&
      !contains(keys(module.management_app.settings), "CALLER_QUALITY_GATE") &&
      !contains(keys(module.runtime_app.settings), "CALLER_APPROVER_ROLE")
    )
    error_message = "The role must add its name, and only to the console."
  }
}

run "metadata_requires_explicit_opt_in" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { records_enabled = true })
      data_store  = merge(var.app_environment.data_store, { records_storage_enabled = true })
    })
  }

  assert {
    condition = (
      module.runtime_app.settings["CALLER_RECORDS_ENABLED"] == "true" &&
      module.data_store.records_bound &&
      contains(module.monitoring.alert_names, "alert-record-drops") &&
      output.environment_manifest.recordings == null
    )
    error_message = "Metadata needs its own store and alert, never an audio binding."
  }
}

run "settings_match_the_application_contract" {
  command = plan

  assert {
    condition = (
      module.runtime_app.settings["CALLER_RECORDS_ENABLED"] == "false" &&
      !module.data_store.records_bound &&
      !contains(module.monitoring.alert_names, "alert-record-drops")
    )
    error_message = "Unbound upgrades must not enable records, provision a store or create a drop alert."
  }

  assert {
    condition = (
      module.runtime_app.settings["CALLER_RECORD_PRODUCTION_TTL_SECONDS"] == "7776000" &&
      module.runtime_app.settings["CALLER_RECORD_TEST_TTL_SECONDS"] == "2592000" &&
      !anytrue([for key in keys(module.management_app.settings) : startswith(key, "CALLER_RECORD")])
    )
    error_message = "Only the runtime configures the record store and its independent retention windows."
  }

  assert {
    condition = alltrue([
      for key in concat(keys(module.management_app.settings), keys(module.runtime_app.settings)) :
      !startswith(key, "CALLER_ENVIRONMENT_") && key != "CALLER_TENANT_DISPLAY_NAME" && key != "CALLER_MANAGEMENT_SHELL"
    ])
    error_message = "Unbound upgrades must not add any display settings to either application."
  }

  assert {
    condition     = module.runtime_app.settings["CALLER_MODE"] == "live" && module.management_app.settings["CALLER_MODE"] == "live"
    error_message = "Both apps start in live mode."
  }

  assert {
    condition     = module.runtime_app.settings["CALLER_TEXT_DEPLOYMENT"] == "gpt-6.2-sol" && module.runtime_app.settings["CALLER_LIVE_REGION"] == "swedencentral" && module.runtime_app.settings["CALLER_AVAILABLE_LIVE_SESSIONS"] == "5"
    error_message = "Runtime model settings must follow the variable file."
  }

  assert {
    condition     = module.runtime_app.settings["CALLER_TEXT_ENDPOINT"] == "https://aif-caller-int.openai.azure.com" && module.runtime_app.settings["CALLER_LIVE_ENDPOINT"] == "https://aif-caller-int.services.ai.azure.com"
    error_message = "The model endpoints follow the created Foundry account's name."
  }

  assert {
    condition     = module.model_access.name == "aif-caller-int" && module.model_access.live_deployment == "gpt-live-1"
    error_message = "The environment creates the Foundry account and the realtime deployment (FR-039)."
  }

  assert {
    condition     = module.management_app.settings["CALLER_MANAGER_ROLE"] == "Configuration.Manager" && module.management_app.settings["CALLER_TEST_ROLE"] == "Configuration.Tester" && module.management_app.settings["CALLER_RUNTIME_ROLE"] == "Runtime.Caller"
    error_message = "Role names must follow the variable file."
  }

  assert {
    condition     = module.management_app.settings["CALLER_MANAGER_SCOPE"] == "api://00000000-0000-4000-8000-000000000005/.default" && module.management_app.settings["CALLER_API_AUDIENCE"] == "00000000-0000-4000-8000-000000000005"
    error_message = "Audience and scope derive from the management registration."
  }

  assert {
    condition     = module.runtime_app.settings["CALLER_WORKLOAD_AUDIENCE"] == "00000000-0000-4000-8000-000000000008" && module.runtime_app.settings["CALLER_WORKLOAD_ROLE"] == "Management.Caller" && module.runtime_app.settings["CALLER_TENANT_ID"] == "00000000-0000-4000-8000-000000000001"
    error_message = "The runtime verifies the management workload token against its own registration and the management role."
  }

  assert {
    condition     = module.management_app.settings["CALLER_RUNTIME_AUDIENCE"] == "00000000-0000-4000-8000-000000000008"
    error_message = "The management app requests tokens for the runtime registration."
  }
}

run "secrets_are_key_vault_references_only" {
  command = plan

  assert {
    condition     = toset(module.management_app.secret_setting_names) == toset(["CALLER_ENTRA_CLIENT_SECRET", "CALLER_SIGNING_KEY_PEM"]) && length(module.runtime_app.secret_setting_names) == 0
    error_message = "Only the management app holds secret references, and only the two approved ones."
  }

  assert {
    condition     = !contains(keys(module.management_app.settings), "CALLER_ENTRA_CLIENT_SECRET") && !contains(keys(module.management_app.settings), "CALLER_SIGNING_KEY_PEM")
    error_message = "Secrets must never be plain settings."
  }
}

run "no_secret_value_appears_in_outputs" {
  command = plan

  assert {
    condition     = !strcontains(jsonencode([output.environment_manifest.identity.roles, output.environment_manifest.public_access, output.environment_manifest.vault_secret_names]), "super-secret-signin-value")
    error_message = "No output may carry a secret value."
  }
}

run "missing_runtime_identity_fails_naming_the_setting" {
  command = plan

  override_data {
    target = data.azurerm_resources.runtime_identity
    values = {
      resources = []
    }
  }

  expect_failures = [terraform_data.identity_check]
}

run "public_access_off_by_default_keeps_everything_private" {
  command = plan

  variables {
    environment = {
      name            = "int"
      tenant_id       = "00000000-0000-4000-8000-000000000001"
      subscription_id = "00000000-0000-4000-8000-000000000002"
      client_id       = "00000000-0000-4000-8000-000000000003"
      location        = "swedencentral"
      tags            = { owner = "platform-team" }
    }
  }

  assert {
    condition     = module.container_app_environment.public_network_access == "Disabled" && module.runtime_app.public_access_enabled == false && module.management_app.public_access_enabled == false
    error_message = "An absent flag means disabled for the environment and both apps (FR-016, FR-017)."
  }

  assert {
    condition     = length(module.runtime_app.allowed_cidrs) == 0 && length(module.management_app.allowed_cidrs) == 0
    error_message = "No allow-list rule exists when public access is off."
  }
}

run "public_access_on_exposes_both_entry_points_with_the_allow_list" {
  command = plan

  variables {
    environment = {
      name            = "int"
      tenant_id       = "00000000-0000-4000-8000-000000000001"
      subscription_id = "00000000-0000-4000-8000-000000000002"
      client_id       = "00000000-0000-4000-8000-000000000003"
      location        = "swedencentral"
      tags            = { owner = "platform-team" }
      public_access   = { enabled = true, allowed_cidrs = ["203.0.113.0/24", "198.51.100.0/24"] }
    }
  }

  assert {
    condition     = module.container_app_environment.public_network_access == "Enabled" && module.runtime_app.public_access_enabled && module.management_app.public_access_enabled
    error_message = "The environment and both designated entry points follow the flag (FR-018)."
  }

  assert {
    condition     = module.runtime_app.allowed_cidrs == tolist(["203.0.113.0/24", "198.51.100.0/24"]) && module.management_app.allowed_cidrs == tolist(["203.0.113.0/24", "198.51.100.0/24"])
    error_message = "Both apps use the same allow-list."
  }
}

run "enabling_without_a_range_is_rejected" {
  command = plan

  variables {
    environment = {
      name            = "int"
      tenant_id       = "00000000-0000-4000-8000-000000000001"
      subscription_id = "00000000-0000-4000-8000-000000000002"
      client_id       = "00000000-0000-4000-8000-000000000003"
      location        = "swedencentral"
      tags            = { owner = "platform-team" }
      public_access   = { enabled = true }
    }
  }

  expect_failures = [var.environment]
}

run "invalid_live_region_is_rejected_naming_the_setting" {
  command = plan

  variables {
    app_environment = {
      resource_group_name = "rg-caller-int-apps"
      container_apps = {
        environment_name = "cae-caller-int"
        runtime = {
          app_name = "ca-caller-int-runtime"
          image    = { repository = "ghcr.io/perfectthymetech/allegro/runtime", tag = "sha-0000000000000000000000000000000000000000" }
        }
        management = {
          app_name = "ca-caller-int-management"
          image    = { repository = "ghcr.io/perfectthymetech/allegro/management", digest = "sha256:0000000000000000000000000000000000000000000000000000000000000000", tag = "sha-0000000000000000000000000000000000000000" }
        }
      }
      identity = {
        resource_group_name      = "rg-caller-int-identity"
        management_app_client_id = "00000000-0000-4000-8000-000000000005"
        runtime_app_client_id    = "00000000-0000-4000-8000-000000000008"
        runtime_identity_name    = "id-caller-int-runtime"
        roles                    = { editor = "Configuration.Manager", tester = "Configuration.Tester", runtime = "Runtime.Caller", management = "Management.Caller" }
        user_group_id            = "00000000-0000-4000-8000-000000000007"
      }
      model = {
        account_name = "aif-caller-int"
        text         = { deployment = "gpt-6.2-sol", model = "gpt-6.2-sol", version = "2026-11-17", sku = "DataZoneStandard", capacity = 50 }
        live         = { deployment = "gpt-live-1", model = "gpt-live-1", version = "2026-09-10", sku = "GlobalStandard", capacity = 10 }
      }
      data_store = {
        name                    = "cosmos-caller-int"
        configuration_audit_ttl = 86400
        call_session_ttl        = 86400
        call_audit_ttl          = 86400
      }
      secret_store = { name = "kv-caller-int" }
      signing_key  = { key_id = "int-1" }
      application = {
        review_reference        = "int-live-review-1"
        reviewed_fingerprint    = "replace-after-review"
        available_live_sessions = 5
        max_input_tokens        = 16384
        max_output_tokens       = 1024
        voice                   = "replace-voice"
        live_region             = "westus"
      }
      monitoring = {
        workspace_name = "log-caller-int"
        retention_days = 30
        daily_cap_gb   = 1
        action_group = {
          name            = "ag-caller-int"
          short_name      = "callerint"
          email_receivers = { operations = "operations@example.invalid" }
        }
        alerts = {
          owner          = "platform-team"
          runbook_url    = "https://example.invalid/docs/runbooks/monitoring.md"
          http_5xx_count = 5
          restart_count  = 3
          cpu_percent    = 80
          memory_percent = 80
        }
      }
    }
  }

  expect_failures = [var.app_environment]
}

# The runtime refuses every model request of a community agent (4 policy tools) below this limit.
run "an_input_token_limit_too_small_for_community_agents_is_rejected" {
  command = plan

  variables {
    app_environment = {
      resource_group_name = "rg-caller-int-apps"
      container_apps = {
        environment_name = "cae-caller-int"
        runtime = {
          app_name = "ca-caller-int-runtime"
          image    = { repository = "ghcr.io/perfectthymetech/allegro/runtime", tag = "sha-0000000000000000000000000000000000000000" }
        }
        management = {
          app_name = "ca-caller-int-management"
          image    = { repository = "ghcr.io/perfectthymetech/allegro/management", tag = "sha-0000000000000000000000000000000000000000" }
        }
      }
      identity = {
        resource_group_name      = "rg-caller-int-identity"
        management_app_client_id = "00000000-0000-4000-8000-000000000005"
        runtime_app_client_id    = "00000000-0000-4000-8000-000000000008"
        runtime_identity_name    = "id-caller-int-runtime"
        roles                    = { editor = "Configuration.Manager", tester = "Configuration.Tester", runtime = "Runtime.Caller", management = "Management.Caller" }
        user_group_id            = "00000000-0000-4000-8000-000000000007"
      }
      model = {
        account_name = "aif-caller-int"
        text         = { deployment = "gpt-6.2-sol", model = "gpt-6.2-sol", version = "2026-11-17", sku = "DataZoneStandard", capacity = 50 }
        live         = { deployment = "gpt-live-1", model = "gpt-live-1", version = "2026-09-10", sku = "GlobalStandard", capacity = 10 }
      }
      data_store = {
        name                    = "cosmos-caller-int"
        configuration_audit_ttl = 86400
        call_session_ttl        = 86400
        call_audit_ttl          = 86400
      }
      secret_store = { name = "kv-caller-int" }
      signing_key  = { key_id = "int-1" }
      application = {
        review_reference        = "int-live-review-1"
        reviewed_fingerprint    = "replace-after-review"
        available_live_sessions = 5
        max_input_tokens        = 8000
        max_output_tokens       = 1024
        voice                   = "replace-voice"
        live_region             = "swedencentral"
      }
      monitoring = {
        workspace_name = "log-caller-int"
        retention_days = 30
        daily_cap_gb   = 1
        action_group = {
          name            = "ag-caller-int"
          short_name      = "callerint"
          email_receivers = { operations = "operations@example.invalid" }
        }
        alerts = {
          owner          = "platform-team"
          runbook_url    = "https://example.invalid/docs/runbooks/monitoring.md"
          http_5xx_count = 5
          restart_count  = 3
          cpu_percent    = 80
          memory_percent = 80
        }
      }
    }
  }

  expect_failures = [var.app_environment]
}

run "too_many_previous_signing_keys_are_rejected" {
  command = plan

  variables {
    app_environment = merge(var.app_environment, {
      signing_key = {
        key_id               = "int-5"
        previous_public_keys = { a = "x", b = "x", c = "x", d = "x" }
      }
    })
  }

  expect_failures = [var.app_environment]
}

run "the_current_key_cannot_also_be_a_previous_key" {
  command = plan

  variables {
    app_environment = merge(var.app_environment, {
      signing_key = {
        key_id               = "int-1"
        previous_public_keys = { int-1 = "x" }
      }
    })
  }

  expect_failures = [var.app_environment]
}

run "the_budget_is_off_without_an_amount" {
  command = plan

  assert {
    condition     = module.monitoring.model_budget == null
    error_message = "An environment file without an amount must plan no budget."
  }
}

run "the_budget_watches_the_account_with_the_models" {
  command = plan

  variables {
    app_environment = merge(var.app_environment, {
      monitoring = merge(var.app_environment.monitoring, { monthly_model_budget = 50 })
    })
  }

  override_resource {
    target          = azurerm_resource_group.apps
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-apps"
    }
  }

  override_resource {
    target          = module.model_access.azurerm_cognitive_account.this
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-apps/providers/Microsoft.CognitiveServices/accounts/aif-caller-int"
    }
  }

  assert {
    condition = (
      module.monitoring.model_budget.amount == 50 &&
      module.monitoring.model_budget.resource_group_id == azurerm_resource_group.apps.id &&
      module.monitoring.model_budget.account_id == module.model_access.account_id
    )
    error_message = "The budget must belong to the resource group and count the account of the model access."
  }
}

run "drafts_are_off_without_a_value" {
  command = plan
  assert {
    condition     = !contains(keys(module.management_app.settings), "CALLER_DRAFT_STORAGE")
    error_message = "Without the value, the console must not get the setting."
  }
}

run "drafts_need_the_explicit_switch" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      data_store = merge(var.app_environment.data_store, { drafts_enabled = true })
    })
  }
  assert {
    condition = (
      module.management_app.settings["CALLER_DRAFT_STORAGE"] == "enabled" &&
      !contains(keys(module.management_app.settings), "CALLER_NOTIFICATION_STORAGE") &&
      !contains(keys(module.runtime_app.settings), "CALLER_DRAFT_STORAGE")
    )
    error_message = "The switch must add one setting, and only to the console."
  }
}

run "the_speech_model_is_off_without_a_value" {
  command = plan
  assert {
    condition = (
      module.model_access.audio_deployment == null &&
      !contains(keys(module.runtime_app.settings), "CALLER_AUDIO_DEPLOYMENT")
    )
    error_message = "Without the value, there must be no deployment and no setting."
  }
}

run "the_speech_model_reaches_only_the_runtime" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        audio = { deployment = "speech", model = "gpt-audio-1.5", version = "2026-02-23", sku = "GlobalStandard", capacity = 1 }
      })
    })
  }
  assert {
    condition = (
      module.runtime_app.settings["CALLER_AUDIO_DEPLOYMENT"] == "speech" &&
      !contains(keys(module.management_app.settings), "CALLER_AUDIO_DEPLOYMENT")
    )
    error_message = "The value must add one setting, and only to the runtime."
  }
}

run "the_speech_model_accepts_no_unknown_field" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        audio = { deployment = "speech", model = "gpt-audio-1.5", version = "2026-02-23", sku = "GlobalStandard", capacity = 1, voice = "alloy" }
      })
    })
  }
  expect_failures = [var.app_environment]
}

run "the_fast_text_model_is_off_without_a_value" {
  command = plan
  assert {
    condition = (
      module.model_access.text_fast_deployment == null &&
      !contains(keys(module.runtime_app.settings), "CALLER_TEXT_FAST_DEPLOYMENT")
    )
    error_message = "Without the value, there must be no deployment and no setting."
  }
}

run "the_fast_text_model_reaches_only_the_runtime" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        text_fast = { deployment = "gpt-6-luna", model = "gpt-6-luna", version = "2026-09-22", sku = "DataZoneStandard", capacity = 50 }
      })
    })
  }
  assert {
    condition = (
      module.runtime_app.settings["CALLER_TEXT_FAST_DEPLOYMENT"] == "gpt-6-luna" &&
      module.runtime_app.settings["CALLER_TEXT_DEPLOYMENT"] == var.app_environment.model.text.deployment &&
      !contains(keys(module.management_app.settings), "CALLER_TEXT_FAST_DEPLOYMENT")
    )
    error_message = "The value must add one setting, and only to the runtime."
  }
}

run "the_fast_text_model_accepts_no_unknown_field" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        text_fast = { deployment = "gpt-6-luna", model = "gpt-6-luna", version = "2026-09-22", sku = "DataZoneStandard", capacity = 50, effort = "low" }
      })
    })
  }
  expect_failures = [var.app_environment]
}

run "the_fast_text_model_needs_every_field" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        text_fast = { deployment = "gpt-6-luna", model = "gpt-6-luna", version = "2026-09-22", capacity = 50 }
      })
    })
  }
  expect_failures = [var.app_environment]
}

run "the_voice_model_adds_no_setting_without_a_choice" {
  command = plan
  assert {
    condition = (
      !contains(keys(module.runtime_app.settings), "CALLER_LIVE_DEPLOYMENT") &&
      !contains(keys(module.runtime_app.settings), "CALLER_LIVE_MODEL")
    )
    error_message = "With the values of today, the runtime must not get a new setting."
  }
}

run "a_second_voice_deployment_alone_adds_no_setting" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        live_alternate = { deployment = "gpt-live-1.1", model = "gpt-live-1.1", version = "2026-11-19", sku = "GlobalStandard", capacity = 10 }
      })
    })
  }
  assert {
    condition = (
      module.model_access.live_deployment == "gpt-live-1" &&
      !contains(keys(module.runtime_app.settings), "CALLER_LIVE_DEPLOYMENT") &&
      !contains(keys(module.runtime_app.settings), "CALLER_LIVE_MODEL")
    )
    error_message = "A second deployment must not change the runtime."
  }
}

run "the_chosen_voice_model_reaches_only_the_runtime" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        live_alternate = { deployment = "gpt-live-1.1", model = "gpt-live-1.1", version = "2026-11-19", sku = "GlobalStandard", capacity = 10 }
        live_in_use    = "gpt-live-1.1"
      })
    })
  }
  assert {
    condition = (
      module.runtime_app.settings["CALLER_LIVE_DEPLOYMENT"] == "gpt-live-1.1" &&
      module.runtime_app.settings["CALLER_LIVE_MODEL"] == "gpt-live-1.1" &&
      !contains(keys(module.management_app.settings), "CALLER_LIVE_DEPLOYMENT") &&
      !contains(keys(module.management_app.settings), "CALLER_LIVE_MODEL")
    )
    error_message = "The choice must add the two settings, and only to the runtime."
  }
}

run "switching_back_removes_the_voice_settings" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        live_alternate = { deployment = "gpt-live-1.1", model = "gpt-live-1.1", version = "2026-11-19", sku = "GlobalStandard", capacity = 10 }
        live_in_use    = "gpt-live-1"
      })
    })
  }
  assert {
    condition = (
      !contains(keys(module.runtime_app.settings), "CALLER_LIVE_DEPLOYMENT") &&
      !contains(keys(module.runtime_app.settings), "CALLER_LIVE_MODEL")
    )
    error_message = "Naming the first deployment again must give the settings of today."
  }
}

run "a_voice_deployment_with_another_name_is_a_setting" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        live = { deployment = "voice", model = "gpt-live-1", version = "2026-09-10", sku = "GlobalStandard", capacity = 10 }
      })
    })
  }
  assert {
    condition = (
      module.runtime_app.settings["CALLER_LIVE_DEPLOYMENT"] == "voice" &&
      module.runtime_app.settings["CALLER_LIVE_MODEL"] == "gpt-live-1"
    )
    error_message = "The runtime must learn a name that is not its default."
  }
}

run "the_first_voice_deployment_accepts_no_unknown_field" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        live = { deployment = "gpt-live-1", model = "gpt-live-1", version = "2026-09-10", sku = "GlobalStandard", capacity = 10, voice = "marin" }
      })
    })
  }
  expect_failures = [var.app_environment]
}

run "the_second_voice_deployment_needs_every_field" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        live_alternate = { deployment = "gpt-live-1.1", model = "gpt-live-1.1", sku = "GlobalStandard", capacity = 10 }
      })
    })
  }
  expect_failures = [var.app_environment]
}

run "the_release_gate_reaches_only_the_console" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      evaluation = { storage_account = "callerintevaluation", enabled = true }
      data_store = merge(var.app_environment.data_store, { drafts_enabled = true })
      application = merge(var.app_environment.application, {
        quality_gate_required = true
        management_shell      = "v2"
        shell_v2 = {
          environment_name        = "Fixture environment"
          environment_description = "Isolated · test only"
          tenant_display_name     = "Fixture organization"
        }
      })
    })
  }
  assert {
    condition = (
      module.management_app.settings["CALLER_QUALITY_GATE"] == "required" &&
      !contains(keys(module.runtime_app.settings), "CALLER_QUALITY_GATE")
    )
    error_message = "The switch must add one setting, and only to the console."
  }
}

run "the_release_gate_is_off_with_false" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, {
        quality_gate_required = false
      })
    })
  }
  assert {
    condition     = !contains(keys(module.management_app.settings), "CALLER_QUALITY_GATE")
    error_message = "With false, the console must not get the setting."
  }
}

run "servers_from_the_console_reach_only_the_console" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      application = merge(var.app_environment.application, { mcp_servers_enabled = true })
    })
  }
  assert {
    condition = (
      module.management_app.settings["CALLER_MCP_SERVERS"] == "enabled" &&
      !contains(keys(module.runtime_app.settings), "CALLER_MCP_SERVERS")
    )
    error_message = "The switch must add one setting, and only to the console."
  }
}

run "servers_from_the_console_are_off_by_default" {
  command = plan
  assert {
    condition     = !contains(keys(module.management_app.settings), "CALLER_MCP_SERVERS")
    error_message = "Without the switch, the console must not get the setting."
  }
}

run "the_release_gate_needs_evaluation" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      data_store = merge(var.app_environment.data_store, { drafts_enabled = true })
      application = merge(var.app_environment.application, {
        quality_gate_required = true
        management_shell      = "v2"
        shell_v2 = {
          environment_name        = "Fixture environment"
          environment_description = "Isolated · test only"
          tenant_display_name     = "Fixture organization"
        }
      })
    })
  }
  expect_failures = [var.app_environment]
}

run "the_release_gate_needs_drafts" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      evaluation = { storage_account = "callerintevaluation", enabled = true }
      application = merge(var.app_environment.application, {
        quality_gate_required = true
        management_shell      = "v2"
        shell_v2 = {
          environment_name        = "Fixture environment"
          environment_description = "Isolated · test only"
          tenant_display_name     = "Fixture organization"
        }
      })
    })
  }
  expect_failures = [var.app_environment]
}

run "the_release_gate_needs_the_v2_console" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      evaluation = { storage_account = "callerintevaluation", enabled = true }
      data_store = merge(var.app_environment.data_store, { drafts_enabled = true })
      application = merge(var.app_environment.application, {
        quality_gate_required = true
      })
    })
  }
  expect_failures = [var.app_environment]
}

run "no_vault_for_keys_of_tools_by_default" {
  command = plan
  assert {
    condition = (
      length(module.tool_keys) == 0 && length(module.tool_keys_endpoint) == 0 &&
      length(azurerm_role_definition.tool_keys) == 0 && length(azurerm_role_assignment.tool_keys) == 0 &&
      length(azurerm_monitor_diagnostic_setting.tool_keys) == 0 &&
      length(output.environment_manifest.private_endpoints) == 3 &&
      !contains(keys(output.environment_manifest), "tool_keys") &&
      !contains(keys(module.management_app.settings), "CALLER_TOOL_KEYS_URI")
    )
    error_message = "Without the object, nothing is planned and the console gets no setting."
  }
}

run "a_prepared_vault_for_keys_of_tools_stays_unknown_to_the_console" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { tool_keys = { name = "kv-caller-int-tools" } })
  }
  assert {
    condition = (
      length(module.tool_keys) == 1 && length(module.tool_keys_endpoint) == 1 &&
      length(output.environment_manifest.private_endpoints) == 4 &&
      !contains(keys(module.management_app.settings), "CALLER_TOOL_KEYS_URI")
    )
    error_message = "The vault exists with its private connection, and the console doesn't know it."
  }
  assert {
    condition = (
      module.tool_keys[0].access.bypass == "None" && length(module.tool_keys[0].access.readers) == 0 &&
      module.secret_store.access.bypass == "AzureServices" && length(module.secret_store.access.readers) == 1
    )
    error_message = "The new vault has no exception and no built-in reader, and the existing vault is unchanged."
  }
  assert {
    condition = (
      length(azurerm_role_assignment.tool_keys) == 1 &&
      azurerm_role_assignment.tool_keys[0].principal_type == "ServicePrincipal" &&
      length(azurerm_role_definition.tool_keys[0].permissions[0].actions) == 0 &&
      toset(azurerm_role_definition.tool_keys[0].permissions[0].data_actions) == toset([
        "Microsoft.KeyVault/vaults/secrets/getSecret/action",
        "Microsoft.KeyVault/vaults/secrets/setSecret/action",
        "Microsoft.KeyVault/vaults/secrets/readMetadata/action",
        "Microsoft.KeyVault/vaults/secrets/update/action",
        "Microsoft.KeyVault/vaults/secrets/recover/action",
        "Microsoft.KeyVault/vaults/secrets/delete",
      ])
    )
    error_message = "One identity gets one role with exactly these data actions."
  }
  assert {
    condition     = one(azurerm_monitor_diagnostic_setting.tool_keys[0].enabled_log).category == "AuditEvent"
    error_message = "Each read of a key goes into the log."
  }
}

run "the_console_alone_may_use_the_vault_and_its_log_goes_to_the_workspace" {
  command = plan
  override_module {
    target          = module.management_identity
    override_during = plan
    outputs = {
      id           = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-apps/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-caller-int-management"
      client_id    = "00000000-0000-4000-8000-000000000030"
      principal_id = "00000000-0000-4000-8000-000000000031"
    }
  }
  override_module {
    target          = module.tool_keys
    override_during = plan
    outputs         = { id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-apps/providers/Microsoft.KeyVault/vaults/kv-caller-int-tools" }
  }
  override_module {
    target          = module.monitoring
    override_during = plan
    outputs = {
      workspace_id    = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-apps/providers/Microsoft.OperationalInsights/workspaces/log-caller-int"
      action_group_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-caller-int-apps/providers/Microsoft.Insights/actionGroups/ag-caller-int"
    }
  }
  variables {
    app_environment = merge(var.app_environment, { tool_keys = { name = "kv-caller-int-tools" } })
  }
  assert {
    condition = (
      azurerm_role_assignment.tool_keys[0].principal_id == module.management_identity.principal_id &&
      azurerm_role_assignment.tool_keys[0].scope == module.tool_keys[0].id &&
      azurerm_monitor_diagnostic_setting.tool_keys[0].target_resource_id == module.tool_keys[0].id &&
      azurerm_monitor_diagnostic_setting.tool_keys[0].log_analytics_workspace_id == module.monitoring.workspace_id
    )
    error_message = "Only the identity of the console has a right, only to this vault, and reads are logged."
  }
}

run "an_enabled_vault_gives_the_console_its_address" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, {
      tool_keys   = { name = "kv-caller-int-tools", enabled = true }
      application = merge(var.app_environment.application, { mcp_servers_enabled = true })
    })
  }
  assert {
    condition = (
      module.management_app.settings["CALLER_TOOL_KEYS_URI"] == "https://kv-caller-int-tools.vault.azure.net" &&
      !contains(keys(module.runtime_app.settings), "CALLER_TOOL_KEYS_URI")
    )
    error_message = "Only the console gets the address of the vault."
  }
}

run "reject_keys_of_tools_outside_int" {
  command = plan
  variables {
    environment = merge(var.environment, { name = "prd" })
    app_environment = merge(var.app_environment, {
      tool_keys   = { name = "kv-caller-prd-tools", enabled = true }
      application = merge(var.app_environment.application, { mcp_servers_enabled = true })
    })
  }
  expect_failures = [var.app_environment]
}

run "reject_keys_of_tools_without_servers_from_the_console" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { tool_keys = { name = "kv-caller-int-tools", enabled = true } })
  }
  expect_failures = [var.app_environment]
}

run "reject_keys_of_tools_in_the_existing_vault" {
  command = plan
  variables {
    app_environment = merge(var.app_environment, { tool_keys = { name = "kv-caller-int" } })
  }
  expect_failures = [var.app_environment]
}
