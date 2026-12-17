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

run "internal_evaluation_without_provider_handoff" {
  command = plan

  variables {
    environment              = jsondecode(file("../../environments/int/int.tfvars.json")).environment
    state                    = jsondecode(file("../../environments/int/int.tfvars.json")).state
    management_signin_secret = "mock-signin" # pragma: allowlist secret
    app_environment = merge(jsondecode(file("../../environments/int/int.tfvars.json")).app_environment, {
      evaluation = {
        name            = "ca-test-evaluation"
        storage_account = "testevalstorage"
        key_id          = "eval-1"
        image_digest    = "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        bind_management = true
        catalogue       = { version = "v1", scenarios = ["hours"], agents = ["shop"], communities = [] }
      }
    })
  }

  assert {
    condition = (
      !module.evaluation_app[0].public_access_enabled &&
      module.evaluation_app[0].settings["EVALUATION_ENVIRONMENT"] == var.environment.name &&
      module.management_app.settings["CALLER_EVALUATION_KEY_ID"] == "eval-1" &&
      contains(module.management_app.secret_setting_names, "CALLER_EVALUATION_KEY_PEM") &&
      alltrue([for k in keys(module.evaluation_app[0].settings) : !can(regex("OPENAI|MODEL|LANGUAGE|ALLOW_REAL|SAS|PRIVATE_KEY", k))])
    )
    error_message = "No public ingress, AI settings, real enablement or signing secret on evaluation."
  }
  assert {
    condition = (
      azurerm_container_app_job.purge[0].schedule_trigger_config[0].cron_expression == "*/5 * * * *" &&
      azurerm_container_app_job.purge[0].template[0].container[0].args[0] == "purge" &&
      length(azurerm_container_app_job.purge[0].secret) == 0 &&
      toset(keys(azurerm_user_assigned_identity.evaluation)) == toset(["api", "purge"]) &&
      toset(keys(azurerm_role_assignment.evaluation)) == toset(["api", "purge"]) &&
      !contains(azurerm_role_definition.evaluation["purge"].permissions[0].data_actions, "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/write")
    )
    error_message = "Independent cleanup must use a separate identity, no CI grants or secrets."
  }
  assert {
    condition = (
      toset(keys(azurerm_monitor_scheduled_query_rules_alert_v2.evaluation)) == toset(["purge", "heartbeat", "audit", "failures", "latency", "capacity"]) &&
      length(azurerm_monitor_metric_alert.evaluation) == 4 &&
      length(module.evaluation_endpoint) == 1
    )
    error_message = "Private Blob endpoint and operational alerts are mandatory."
  }
}

run "storage_before_image_publication" {
  command = plan
  variables {
    environment              = jsondecode(file("../../environments/int/int.tfvars.json")).environment
    state                    = jsondecode(file("../../environments/int/int.tfvars.json")).state
    management_signin_secret = "mock-signin" # pragma: allowlist secret
    app_environment = merge(jsondecode(file("../../environments/int/int.tfvars.json")).app_environment, {
      evaluation = merge(jsondecode(file("../../environments/int/int.tfvars.json")).app_environment.evaluation, {
        image_digest = null, bind_management = false
      })
    })
  }
  assert {
    condition = (
      length(module.evaluation_endpoint) == 1 && length(module.evaluation_app) == 0 &&
      length(azurerm_role_assignment.evaluation) == 0 &&
      !contains(keys(module.management_app.settings), "CALLER_EVALUATION_ENDPOINT")
    )
    error_message = "Do not fabricate a published image or change management's reviewed manifest."
  }
}
