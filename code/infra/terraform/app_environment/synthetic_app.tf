locals {
  # The first NIC address need not serve the OpenAI hostname on a multi-zone endpoint.
  model_private_ips = local.evaluating ? flatten([
    for zone in module.synthetic_endpoint["model"].private_dns_zone_configs : [
      for record in zone.record_sets : record.ip_addresses
      if record.type == "A" && lower(record.name) == lower(local.evaluation.names.model)
    ] if lower(zone.private_dns_zone_id) == lower(local.zones.openai)
  ]) : []

  supervisor_settings = local.evaluating ? {
    AZURE_CLIENT_ID     = module.synthetic_identity["job"].client_id
    AZURE_TENANT_ID     = var.environment.tenant_id
    CONTROL_ORIGIN      = "https://${local.evaluation.names.controller}.${module.container_app_environment.default_domain}"
    CONTROL_AUDIENCE    = local.control.api_client_id
    MODEL_ENDPOINT      = local.evaluation_services.model_endpoint
    MODEL_PRIVATE_IP    = length(local.model_private_ips) == 1 ? local.model_private_ips[0] : null
    MODEL_DEPLOYMENT    = local.evaluation_services.deployment
    LANGUAGE_ENDPOINT   = local.evaluation_services.language_endpoint
    LANGUAGE_PRIVATE_IP = module.synthetic_endpoint["language"].private_ip_address
    LANGUAGE            = "en"
    RELEASE             = jsonencode(local.evaluation.release)
    SCHEDULE            = jsonencode({ for k, v in local.schedule : k => v if contains(["model_calls", "startup_seconds", "verification_seconds", "cancellation_margin_seconds", "evaluation_seconds"], k) })
    WORKLOAD_LIMITS     = jsonencode({ for k, v in local.evaluation.sizing.workloads.ci : k => v if k != "sources" })
    SIZING_FINGERPRINT  = local.evaluation.sizing.fingerprint
  } : {}
}

# Manual trigger only. Admission, one-use claims and the original dispatch deadline
# are enforced by the controller and supervisor, not by the replica settings.
resource "azurerm_container_app_job" "synthetic" {
  count = local.evaluating ? 1 : 0

  name                         = local.evaluation.names.job
  resource_group_name          = azurerm_resource_group.apps.name
  location                     = var.environment.location
  container_app_environment_id = module.container_app_environment.id
  workload_profile_name        = "Consumption"
  replica_timeout_in_seconds   = local.limits.timeout_seconds
  replica_retry_limit          = 0
  tags                         = local.tags

  lifecycle {
    precondition {
      condition     = length(local.model_private_ips) == 1
      error_message = "The model endpoint must publish exactly one address for its OpenAI private DNS A record."
    }
  }

  identity {
    type         = "UserAssigned"
    identity_ids = [module.synthetic_identity["job"].id]
  }
  manual_trigger_config {
    parallelism              = 1
    replica_completion_count = 1
  }
  template {
    container {
      name    = "supervisor"
      image   = "${local.evaluation.release.image}@${local.evaluation.release.digest}"
      command = ["python", "-m", "synthetic_evaluation.supervisor"]
      cpu     = local.limits.cpu
      memory  = "${local.limits.memory_gib}Gi"

      dynamic "env" {
        for_each = local.supervisor_settings
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
}

locals {
  synthetic_signals = local.evaluating ? {
    failure    = "where event == 'failure'"
    latency    = "where todouble(signal.elapsed_seconds) > 1500"
    dependency = "where event in ('dependency_failure', 'throttled')"
    saturation = "where todouble(signal.cpu_percent) >= ${var.app_environment.monitoring.alerts.cpu_percent} or todouble(signal.memory_percent) >= ${var.app_environment.monitoring.alerts.memory_percent}"
    cost       = "where todouble(signal.period_exposure) >= ${local.limits.alert_threshold} or todouble(signal.residual_per_hour) > ${local.limits.residual_per_hour}"
    quarantine = "where event == 'quarantine'"
    missing    = <<-KQL
      where signal.service == 'synthetic-controller' and ContainerAppName_s == '${local.evaluation.names.controller}'
      | summarize deadline = minif(tolong(signal.deadline_unix), event == 'admitted'), completed = countif(event == 'completed') by execution_ref
      | where unixtime_seconds_todatetime(deadline) <= now() and completed == 0
    KQL
  } : {}
}

resource "azurerm_monitor_scheduled_query_rules_alert_v2" "synthetic" {
  for_each = local.synthetic_signals

  name                  = "alert-${local.evaluation.names.job}-${each.key}"
  resource_group_name   = azurerm_resource_group.apps.name
  location              = var.environment.location
  scopes                = [module.monitoring.workspace_id]
  severity              = 2
  evaluation_frequency  = "PT5M"
  window_duration       = "PT1H"
  skip_query_validation = true
  tags                  = local.tags

  criteria {
    query                   = <<-KQL
      ContainerAppConsoleLogs_CL
      | where ContainerAppName_s == '${local.evaluation.names.controller}' or column_ifexists("JobName_s", "") == '${local.evaluation.names.job}' or ContainerAppName_s == '${local.evaluation.names.job}'
      | extend signal = parse_json(Log_s)
      | where signal.service in ('synthetic-controller', 'synthetic-supervisor')
      | extend execution_ref = tostring(signal.execution_ref), event = tostring(signal.event)
      | where execution_ref matches regex '^[a-zA-Z0-9_-]{1,128}$'
      | ${each.value}
      | summarize Count = count() by execution_ref
    KQL
    time_aggregation_method = "Total"
    metric_measure_column   = "Count"
    operator                = "GreaterThan"
    threshold               = 0
    dimension {
      name     = "execution_ref"
      operator = "Include"
      values   = ["*"]
    }
  }

  action {
    action_groups = [module.monitoring.action_group_id]
  }
}
