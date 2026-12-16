locals {
  evaluation      = var.app_environment.synthetic_evaluation
  evaluation_mode = local.evaluation == null ? "off" : local.evaluation.mode
  evaluating      = local.evaluation_mode == "enabled"
  control         = var.app_environment.synthetic_controller
  limits          = local.evaluating ? local.evaluation.sizing.cost_controls : null
  schedule        = local.evaluating ? local.evaluation.sizing.schedule : null

  synthetic_zones = local.evaluating ? {
    model    = [local.zones.openai, local.zones.cognitive, local.zones.ai_services]
    language = [local.zones.cognitive]
  } : {}
  evaluation_services = local.evaluating ? {
    model_account_id    = azurerm_cognitive_account.synthetic["model"].id
    model_endpoint      = "https://${local.evaluation.names.model}.openai.azure.com"
    deployment          = azurerm_cognitive_deployment.synthetic[0].name
    model_version       = azurerm_cognitive_deployment.synthetic[0].model[0].version
    language_account_id = azurerm_cognitive_account.synthetic["language"].id
    language_endpoint   = "https://${local.evaluation.names.language}.cognitiveservices.azure.com"
  } : null
}

# Delivery additionally checks the complete record, sizing and approvals at both plan and apply.
resource "terraform_data" "synthetic" {
  count = local.evaluating ? 1 : 0
  input = local.evaluation.sizing.fingerprint

  lifecycle {
    precondition {
      condition = try(
        var.environment.name == "int" && var.environment.public_access.enabled &&
        var.environment.location == "swedencentral" && local.evaluation.region == var.environment.location &&
        length(distinct(values(local.evaluation.names))) == 5 &&
        length(setintersection(values(local.evaluation.names), [
          local.apps.runtime.app_name, local.apps.management.app_name,
          var.app_environment.model.account_name, var.state.storage_account_name
        ])) == 0 &&
        contains(["S", "S0"], local.evaluation.language_tier) &&
        local.evaluation.capacity > 0 && floor(local.evaluation.capacity) == local.evaluation.capacity &&
        local.limits.replicas == 1 && local.limits.timeout_seconds > 0 && local.limits.timeout_seconds <= 1800 &&
        local.limits.cpu >= 0.25 && local.limits.cpu <= 4 && local.limits.cpu % 0.25 == 0 &&
        local.limits.memory_gib == 2 * local.limits.cpu &&
        local.schedule.model_calls > 0 && local.schedule.model_calls <= 500 &&
        contains(["smoke", "suite"], local.evaluation.release.profile) &&
        local.schedule.model_calls == local.evaluation.release.expected_calls.model &&
        local.schedule.cancellation_margin_seconds > 0 &&
        local.limits.alert_threshold > 0 && local.limits.period_hours > 0, false
      )
      error_message = "Synthetic evaluation requires an existing reachable environment, isolated regional names and bounded resources."
    }

    precondition {
      condition = try(
        can(regex("^[0-9a-f]{64}$", local.evaluation.sizing.fingerprint)) &&
        length(local.evaluation.evidence) == 5 &&
        toset(local.evaluation.evidence[*].category) == toset(["model", "language", "network_identity", "handling", "sizing"]) &&
        alltrue([for item in local.evaluation.evidence :
          trimspace(item.owner) != "" &&
          timecmp("${item.observed}T00:00:00Z", plantimestamp()) <= 0 &&
          timecmp("${item.observed}T00:00:00Z", timeadd(plantimestamp(), "-744h")) > 0 &&
          (item.expiry == null ? true : timecmp("${item.expiry}T23:59:59Z", plantimestamp()) >= 0)
        ]), false
      )
      error_message = "Synthetic allocation requires current reviewed evidence for all categories and a sizing fingerprint."
    }
  }
}

resource "azurerm_cognitive_account" "synthetic" {
  for_each = local.synthetic_zones

  name                          = local.evaluation.names[each.key]
  resource_group_name           = azurerm_resource_group.apps.name
  location                      = var.environment.location
  kind                          = each.key == "model" ? "AIServices" : "TextAnalytics"
  sku_name                      = each.key == "model" ? "S0" : local.evaluation.language_tier
  custom_subdomain_name         = local.evaluation.names[each.key]
  local_auth_enabled            = false
  public_network_access_enabled = false
  tags                          = local.tags

  network_acls {
    default_action = "Deny"
  }

  depends_on = [terraform_data.synthetic]
}

resource "azurerm_cognitive_deployment" "synthetic" {
  count = local.evaluating ? 1 : 0

  name                   = "gpt-6-luna"
  cognitive_account_id   = azurerm_cognitive_account.synthetic["model"].id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = "gpt-6-luna"
    version = local.evaluation.release.model_version
  }
  sku {
    name     = "GlobalStandard"
    capacity = local.evaluation.capacity
  }
}

module "synthetic_endpoint" {
  source   = "../modules/private-endpoint"
  for_each = local.synthetic_zones

  name                 = "pe-${local.evaluation.names[each.key]}"
  resource_group_name  = azurerm_resource_group.apps.name
  location             = var.environment.location
  subnet_id            = local.network.private_endpoint_subnet_id
  target_resource_id   = azurerm_cognitive_account.synthetic[each.key].id
  subresource_names    = ["account"]
  private_dns_zone_ids = each.value
  tags                 = local.tags
}

module "synthetic_identity" {
  source   = "../modules/workload-identity"
  for_each = local.evaluating ? toset(["job", "controller", "dispatch"]) : toset([])

  name                = "id-${local.evaluation.names.job}-${each.key}"
  resource_group_name = azurerm_resource_group.apps.name
  location            = var.environment.location
  tags                = local.tags
  depends_on          = [terraform_data.synthetic]
}

locals {
  synthetic_principals = { model = "job", language = "job", job = "controller", state = "controller" }
  synthetic_scopes = local.evaluating ? {
    model    = local.evaluation_services.model_account_id
    language = local.evaluation_services.language_account_id
    job      = azurerm_container_app_job.synthetic[0].id
    state    = azapi_resource.synthetic_container[0].id
  } : {}
  synthetic_data_actions = {
    model    = ["Microsoft.CognitiveServices/accounts/OpenAI/deployments/chat/completions/action"]
    language = ["Microsoft.CognitiveServices/accounts/Language/analyze-text/action"]
    state = [
      "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/read",
      "Microsoft.Storage/storageAccounts/blobServices/containers/blobs/write"
    ]
  }
}

resource "azurerm_role_definition" "synthetic" {
  for_each = local.evaluating ? local.synthetic_principals : {}

  name  = "${local.evaluation.names.job}-${each.key}"
  scope = azurerm_resource_group.apps.id
  permissions {
    actions = each.key == "job" ? [
      "Microsoft.App/jobs/read",
      "Microsoft.App/jobs/start/action",
      "Microsoft.App/jobs/execution/read",
      "Microsoft.App/jobs/stop/execution/action"
    ] : []
    data_actions = lookup(local.synthetic_data_actions, each.key, [])
  }
}

resource "azurerm_role_assignment" "synthetic" {
  for_each = azurerm_role_definition.synthetic

  scope              = local.synthetic_scopes[each.key]
  role_definition_id = each.value.role_definition_resource_id
  principal_id       = module.synthetic_identity[local.synthetic_principals[each.key]].principal_id
  principal_type     = "ServicePrincipal"
}
