locals {
  evaluation      = var.app_environment.synthetic_evaluation
  evaluation_mode = local.evaluation == null ? "off" : local.evaluation.mode
  evaluating      = local.evaluation_mode == "enabled"
  control         = var.app_environment.synthetic_controller
  limits          = local.evaluating ? local.evaluation.sizing.cost_controls : null
  schedule        = local.evaluating ? local.evaluation.sizing.schedule : null
  sizing          = local.evaluating ? local.evaluation.sizing : null
  workloads       = try(local.sizing.workloads, {})
  prices          = try(local.sizing.prices, null)
  evidence        = try({ for item in local.evaluation.evidence : item.category => item }, {})
  model_proof     = try(local.evidence.model.value_or_ref, null)
  language_proof  = try(local.evidence.language.value_or_ref, null)
  reference       = "(?i)^[a-z0-9][a-z0-9_-]{0,38}$"
  placeholder     = "(?i)^(catalog(ue)?([-_].*)?|unknown|none|pending|tbd)$"

  proof_references = try(concat(
    [for item in local.evaluation.evidence : item.owner],
    [local.model_proof.eligibility, local.language_proof.availability, local.evidence.sizing.value_or_ref],
    [for key in ["model_private_endpoint", "language_private_endpoint", "private_dns", "managed_identities"] : local.evidence.network_identity.value_or_ref[key]],
    [for key in ["data_use", "provider_access", "monitoring", "retention", "deletion"] : local.evidence.handling.value_or_ref[key]],
    flatten([for w in local.workloads : [for source in w.sources : source.ref]])
  ), null)
  input_dates = try(concat(
    [local.prices.observed],
    [for item in local.evaluation.evidence : item.observed],
    flatten([for w in local.workloads : [for source in w.sources : source.observed]])
  ), null)
  # Charge both workloads at their simultaneous peaks, plus the owner reserve.
  demand = try({
    rpm                  = sum([for w in local.workloads : w.r])
    tpm                  = sum([for w in local.workloads : w.r * w.k])
    detection_rpm        = sum([for w in local.workloads : w.d])
    pii_rpm              = sum([for w in local.workloads : w.p])
    requests_per_second  = sum([for w in local.workloads : w.maxima.burst_per_second])
    tokens_per_second    = sum([for w in local.workloads : w.maxima.burst_per_second * w.k])
    detection_per_second = sum([for w in local.workloads : w.maxima.burst_per_second])
    pii_per_second       = sum([for w in local.workloads : w.maxima.burst_per_second])
  }, null)
  compute_per_second = try(local.limits.replicas * (
    local.limits.cpu * local.prices.per_cpu_second + local.limits.memory_gib * local.prices.per_gib_second
  ), null)
  cost_per_case = try({ for name, w in local.workloads : name => (
    w.k * local.prices.per_thousand_tokens / 1000 +
    w.maxima.documents * ceil(w.maxima.document_chars / 1000) *
    (w.maxima.detection_per_case + w.maxima.pii_per_case) *
    local.prices.per_language_transaction
  ) }, null)
  planned_cost = try(
    local.schedule.model_calls * local.cost_per_case.ci +
    local.schedule.backlog_cases * local.cost_per_case.application +
    local.schedule.evaluation_seconds * local.compute_per_second +
    local.prices.control_per_run + local.prices.telemetry_per_run, null
  )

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
        local.evaluation.release.profile == "smoke" &&
        local.evaluation.release.expected_counts == { cases = 1, checks = 3 } &&
        local.evaluation.release.expected_calls == { model = 1, detection = 1, pii = 1 } &&
        local.schedule.model_calls == local.evaluation.release.expected_calls.model &&
        local.schedule.cancellation_margin_seconds > 0 &&
        local.limits.alert_threshold > 0 && local.limits.period_hours > 0, false
      )
      error_message = "Synthetic evaluation requires an existing reachable environment, isolated regional names and bounded resources."
    }

    precondition {
      condition = try(
        can(regex("^[0-9a-f]{64}$", local.evaluation.sizing.fingerprint)) &&
        startswith(jsonencode(local.evaluation.evidence), "[") &&
        toset(keys(local.evidence)) == toset(["model", "language", "network_identity", "handling", "sizing"]) &&
        alltrue([for item in local.evaluation.evidence :
          length(setsubtract(keys(item), ["category", "owner", "observed", "expiry", "value_or_ref"])) == 0 &&
          (!contains(keys(item), "expiry") ? true : timecmp("${item.expiry}T23:59:59Z", plantimestamp()) >= 0)
        ]) &&
        alltrue([for date in local.input_dates :
          timecmp("${date}T00:00:00Z", plantimestamp()) <= 0 &&
          timecmp("${date}T00:00:00Z", timeadd(plantimestamp(), "-744h")) > 0 &&
          timecmp("${date}T00:00:00Z", "${local.evidence.sizing.observed}T00:00:00Z") <= 0
        ]) &&
        alltrue([for ref in local.proof_references :
          ref == tostring(ref) && can(regex(local.reference, ref)) && !can(regex(local.placeholder, ref))
        ]) &&
        length(keys(local.model_proof)) == 14 && length(keys(local.language_proof)) == 10 &&
        length(keys(local.evidence.network_identity.value_or_ref)) == 4 &&
        length(keys(local.evidence.handling.value_or_ref)) == 7 &&
        local.evidence.handling.value_or_ref.regional_processing_and_storage == "swedencentral" &&
        local.evidence.handling.value_or_ref.global_processing == "inference-only" &&
        local.model_proof.subscription_id == var.environment.subscription_id &&
        local.model_proof.deployment == "gpt-6-luna" && local.model_proof.version == "2026-09-22" &&
        local.model_proof.sku == "GlobalStandard" &&
        local.language_proof.tier == local.evaluation.language_tier && local.language_proof.language == "en",
        false
      )
      error_message = "Synthetic allocation requires complete, current model, Language, private access, handling and sizing evidence for this subscription."
    }

    precondition {
      condition = try(
        toset(keys(local.workloads)) == toset(["ci", "application"]) &&
        local.workloads.ci.concurrency == 1 &&
        toset(keys(local.sizing.reserve)) == toset(keys(local.demand)) &&
        alltrue([for key, peak in local.demand :
          local.sizing.reserve[key] > 0 && floor(local.sizing.reserve[key]) == local.sizing.reserve[key] &&
          try(local.model_proof[key], local.language_proof[key]) >= peak + local.sizing.reserve[key]
        ]) &&
        alltrue([for key in ["rpm", "tpm"] :
          local.evaluation.capacity * local.model_proof["${key}_per_unit"] >= local.demand[key] + local.sizing.reserve[key]
        ]) &&
        alltrue([for n in concat(
          [for k in ["rpm", "tpm", "rpm_per_unit", "tpm_per_unit", "requests_per_second", "tokens_per_second", "input_tokens", "output_tokens", "context_tokens"] : local.model_proof[k]],
          [for k in ["detection_rpm", "pii_rpm", "detection_per_second", "pii_per_second", "documents", "document_chars", "request_bytes"] : local.language_proof[k]],
          values(local.schedule)
        ) : n == floor(n) && n > 0]) &&
        alltrue([for key, w in local.workloads :
          length(w.sources) > 0 && length(w.maxima) == 10 &&
          alltrue([for n in concat([w.r, w.k, w.d, w.p, w.time_budget, w.concurrency], values(w.maxima)) : n > 0 && floor(n) == n]) &&
          w.maxima.input_tokens + w.maxima.output_tokens <= min(w.k, w.maxima.context_tokens) &&
          w.d >= w.r * w.maxima.detection_per_case && w.p >= w.r * w.maxima.pii_per_case &&
          w.maxima.burst_per_second * 60 >= max(w.r, w.d, w.p) &&
          alltrue([for field in ["input_tokens", "output_tokens", "context_tokens"] : w.maxima[field] <= local.model_proof[field]]) &&
          alltrue([for field in ["documents", "document_chars", "request_bytes"] : w.maxima[field] <= local.language_proof[field]])
        ]), false
      )
      error_message = "Synthetic capacity must cover both complete workloads, model units, Language limits, bursts and reserves."
    }

    precondition {
      condition = try(
        sum([for k, n in local.schedule : n if endswith(k, "_seconds") && k != "backlog_drain_seconds"]) < 1800 &&
        local.schedule.evaluation_seconds <= local.limits.timeout_seconds &&
        alltrue([for name, window in {
          ci          = { cases = local.schedule.model_calls, seconds = local.schedule.evaluation_seconds }
          application = { cases = local.schedule.backlog_cases, seconds = local.schedule.backlog_drain_seconds }
          } : window.seconds <= local.workloads[name].time_budget &&
          ceil(window.cases / local.workloads[name].concurrency) * local.workloads[name].maxima.seconds_per_case <= window.seconds &&
          window.cases * 60 <= local.workloads[name].r * window.seconds &&
          window.cases * 60 * local.workloads[name].maxima.detection_per_case <= local.workloads[name].d * window.seconds &&
          window.cases * 60 * local.workloads[name].maxima.pii_per_case <= local.workloads[name].p * window.seconds
        ]) &&
        can(regex("^[A-Z]{3}$", local.prices.currency)) && local.prices.currency == local.limits.currency &&
        alltrue([for key, price in local.prices : price > 0 if !contains(["currency", "observed"], key)]) &&
        alltrue([for address in [local.limits.recipient, local.limits.escalation] : can(regex("^[A-Za-z0-9._+-]{1,39}@[A-Za-z0-9-]{1,39}(\\.[A-Za-z0-9-]{1,39})+$", address))]) &&
        lower(local.limits.recipient) != lower(local.limits.escalation) &&
        floor(local.limits.period_hours) == local.limits.period_hours &&
        floor(local.limits.timeout_seconds) == local.limits.timeout_seconds &&
        local.limits.planned_run >= local.planned_cost &&
        local.limits.residual_per_hour >= 3600 * local.compute_per_second + local.prices.standing_per_hour, false
      )
      error_message = "Synthetic schedules must fit both workloads and the dispatch deadline, with current prices, alert contacts and sufficient run and residual cost bounds."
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
