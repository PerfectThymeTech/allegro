# Private evaluation AI services for #192. Absent configuration creates nothing;
# removing it plans the reviewed teardown. No identity, grant or workload is
# created here: a later reviewed consumer adds its own access.
locals {
  evaluation  = var.app_environment.synthetic_evaluation
  evaluating  = local.evaluation != null
  evidence    = try(local.evaluation.evidence, {})
  reference   = "(?i)^[a-z0-9][a-z0-9_-]{0,38}$"
  placeholder = "(?i)^(catalog.*|unknown|none|pending|tbd)$"
  # The reviewed evaluation model version (FR-006); never upgraded automatically.
  synthetic_model_version = "2026-09-22"

  # Closed schema of app_environment.synthetic_evaluation: every attribute is
  # required and no other is accepted. Each evidence item is a reviewed,
  # non-sensitive record: owner, observed and expiry dates (YYYY-MM-DD) and a
  # reference, plus the checked facts.
  synthetic_record = { owner = "string", observed = "string", expiry = "string", ref = "string" }
  synthetic_schema = {
    evaluation = { names = "object", capacity = "number", language_tier = "string", evidence = "object" }
    names      = { model = "string", language = "string" }
    evidence   = { model = "object", language = "object", network = "object", handling = "object", sizing = "object" }
    model = merge(local.synthetic_record, {
      subscription_id = "string", deployment = "string", version = "string", sku = "string"
      rpm_per_unit    = "number", tpm_per_unit = "number", quota_tpm = "number"
    })
    language = merge(local.synthetic_record, { tier = "string", language = "string", detection_rpm = "number", pii_rpm = "number" })
    # Private endpoint and managed identity support for both services.
    network = local.synthetic_record
    # Data use, provider access, monitoring, retention and deletion terms.
    handling = merge(local.synthetic_record, { processing_region = "string", global_processing = "string" })
    # Combined peak demand of synthetic CI and the evaluation application.
    sizing = merge(local.synthetic_record, { rpm = "number", tpm = "number", detection_rpm = "number", pii_rpm = "number" })
  }
  # The raw value's JSON form shows its type without converting it; null matches none.
  synthetic_kinds = { string = "^\"", number = "^-?[0-9]", object = "^\\{" }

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

# Plan and saved-plan apply both evaluate these checks before any evaluation resource.
resource "terraform_data" "synthetic_evidence" {
  count = local.evaluating ? 1 : 0

  lifecycle {
    precondition {
      condition = try(alltrue([for item in values(local.evidence) :
        can(regex(local.reference, item.owner)) && !can(regex(local.placeholder, item.owner)) &&
        can(regex(local.reference, item.ref)) && !can(regex(local.placeholder, item.ref)) &&
        timecmp("${item.observed}T00:00:00Z", plantimestamp()) <= 0 &&
        timecmp("${item.observed}T00:00:00Z", timeadd(plantimestamp(), "-744h")) > 0 &&
        timecmp("${item.expiry}T23:59:59Z", plantimestamp()) >= 0 &&
        timecmp("${item.observed}T00:00:00Z", "${local.evidence.sizing.observed}T00:00:00Z") <= 0
      ]), false)
      error_message = "Every evidence item needs an owner, a non-placeholder reference and a date within 30 days and before its expiry; sizing must be at least as recent as all other evidence."
    }

    # timestamp() is unknown while planning, so Terraform repeats this check when a saved plan is applied.
    precondition {
      condition = try(alltrue([for item in values(local.evidence) :
        timecmp("${item.observed}T00:00:00Z", timeadd(timestamp(), "-744h")) > 0 &&
        timecmp("${item.expiry}T23:59:59Z", timestamp()) >= 0
      ]), false)
      error_message = "Evidence became older than 30 days or passed its expiry before apply; refresh it and plan again."
    }

    precondition {
      condition = try(
        local.evidence.model.subscription_id == var.environment.subscription_id &&
        local.evidence.model.deployment == "gpt-6-luna" && local.evidence.model.version == local.synthetic_model_version &&
        local.evidence.model.sku == "GlobalStandard" &&
        local.evidence.language.tier == local.evaluation.language_tier && local.evidence.language.language == "en" &&
        local.evidence.handling.processing_region == "swedencentral" &&
        local.evidence.handling.global_processing == "inference-only", false
      )
      error_message = "Evidence must cover this subscription, gpt-6-luna 2026-09-22 Global Standard, English Language at the configured tier, and Sweden Central handling with only inference processed globally."
    }

    precondition {
      condition = try(
        alltrue([for n in [
          local.evidence.model.rpm_per_unit, local.evidence.model.tpm_per_unit, local.evidence.model.quota_tpm,
          local.evidence.language.detection_rpm, local.evidence.language.pii_rpm,
          local.evidence.sizing.rpm, local.evidence.sizing.tpm, local.evidence.sizing.detection_rpm, local.evidence.sizing.pii_rpm
        ] : n > 0 && floor(n) == n]) &&
        local.evaluation.capacity * local.evidence.model.rpm_per_unit >= local.evidence.sizing.rpm &&
        local.evaluation.capacity * local.evidence.model.tpm_per_unit >= local.evidence.sizing.tpm &&
        local.evidence.model.quota_tpm >= local.evaluation.capacity * local.evidence.model.tpm_per_unit &&
        local.evidence.language.detection_rpm >= local.evidence.sizing.detection_rpm &&
        local.evidence.language.pii_rpm >= local.evidence.sizing.pii_rpm, false
      )
      error_message = "Model capacity, usable quota and Language limits must cover the recalculated combined demand of synthetic CI and the evaluation application."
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

  depends_on = [terraform_data.synthetic_evidence]
}

resource "azurerm_cognitive_deployment" "synthetic" {
  count = local.evaluating ? 1 : 0

  name                   = "gpt-6-luna"
  cognitive_account_id   = azurerm_cognitive_account.synthetic["model"].id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = "gpt-6-luna"
    version = local.synthetic_model_version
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
