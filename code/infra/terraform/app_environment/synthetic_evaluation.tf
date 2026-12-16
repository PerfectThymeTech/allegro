locals {
  evaluation      = var.app_environment.synthetic_evaluation
  evaluation_mode = local.evaluation == null ? "off" : local.evaluation.mode
  evaluating      = local.evaluation_mode == "enabled"
  control         = var.app_environment.synthetic_controller
  limits          = local.evaluating ? local.evaluation.sizing.cost_controls : null
  schedule        = local.evaluating ? local.evaluation.sizing.schedule : null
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
