module "monitoring" {
  source = "../modules/monitoring"

  workspace_name      = var.app_environment.monitoring.workspace_name
  resource_group_name = azurerm_resource_group.apps.name
  location            = var.environment.location
  retention_days      = var.app_environment.monitoring.retention_days
  daily_cap_gb        = var.app_environment.monitoring.daily_cap_gb
  action_group        = var.app_environment.monitoring.action_group
  alerts              = var.app_environment.monitoring.alerts
  tags                = local.tags

  app_ids = {
    runtime    = module.runtime_app.id
    management = module.management_app.id
  }
}

locals {
  recording_events = <<-KQL
      ContainerAppConsoleLogs_CL
      | where Log_s has 'recording'
      | extend entry = parse_json(Log_s)
      | extend eventName = tostring(entry.event), reason = tostring(entry.reason_code)
    KQL
  recording_alerts = {
    capture = {
      window = "PT5M"
      query  = "| where eventName == 'recording.failed' | summarize Count = count()"
    }
    overdue = {
      window = "PT5M"
      query  = "| where eventName == 'recording.sweep' and tolong(entry.lag_seconds) > 7200 | summarize Count = count()"
    }
    heartbeat = {
      window = "PT2H"
      query  = "| where eventName == 'recording.sweep' and tostring(entry.outcome) == 'success' | summarize Count = iff(count() == 0, 1, 0)"
    }
    audit = {
      window = "PT15M"
      query  = <<-KQL
          | where eventName startswith 'recording.' and eventName != 'recording.run_check'
          | summarize firstFailure = minif(TimeGenerated, reason == 'audit_unavailable'), arg_max(TimeGenerated, reason) by tostring(entry.correlation_id)
          | where reason == 'audit_unavailable' and firstFailure <= ago(5m)
          | summarize Count = count()
        KQL
    }
    pending = {
      window = "PT15M"
      query  = <<-KQL
          | where eventName == 'recording.run_check' and reason == 'complete'
          | extend stalled = toint(entry.stalled)
          | summarize arg_max(TimeGenerated, stalled)
          | project Count = iff(isnull(TimeGenerated) or TimeGenerated <= ago(5m) or stalled == 1, 1, 0)
        KQL
    }
  }
}

resource "azurerm_monitor_scheduled_query_rules_alert_v2" "recordings" {
  for_each = local.recordings == null ? {} : local.recording_alerts

  name                  = "alert-recording-${each.key}"
  resource_group_name   = azurerm_resource_group.apps.name
  location              = var.environment.location
  scopes                = [module.monitoring.workspace_id]
  description           = "Recording ${each.key}. Owner: ${var.app_environment.monitoring.alerts.owner}. Runbook: ${var.app_environment.monitoring.alerts.runbook_url}"
  severity              = 2
  evaluation_frequency  = "PT5M"
  window_duration       = each.value.window
  skip_query_validation = true
  tags                  = local.tags

  criteria {
    query                   = "${local.recording_events}${each.value.query}"
    time_aggregation_method = "Total"
    metric_measure_column   = "Count"
    operator                = "GreaterThan"
    threshold               = 0
  }
  action {
    action_groups = [module.monitoring.action_group_id]
  }
}

locals {
  evaluation_alert  = "Evaluation on-call: https://github.com/PerfectThymeTech/allegro/blob/main/docs/runbooks/evaluation.md"
  evaluation_events = <<-KQL
    ContainerAppConsoleLogs_CL
    | extend entry = parse_json(Log_s)
    | where entry.service == 'evaluation' and entry.environment == '${var.environment.name}'
    | extend eventName = tostring(entry.event), outcome = tostring(entry.outcome), measurement = todouble(entry.value)
  KQL
  evaluation_queries = {
    purge     = "where eventName in ('evaluation.purge.failure', 'evaluation.purge.late')"
    heartbeat = "where eventName == 'evaluation.scheduled.heartbeat' | summarize beats=count() | where beats == 0"
    audit     = "where eventName == 'evaluation.dependency.audit'"
    failures  = "summarize total=countif(eventName == 'evaluation.request'), errors=countif(eventName == 'evaluation.request' and outcome == 'failure'), dependencies=countif(eventName startswith 'evaluation.dependency.') | where errors > total * 0.01 or dependencies > total * 0.01"
    latency   = "where eventName == 'evaluation.duration' | summarize p95=percentile(measurement, 95) | where p95 > 2"
    capacity  = "where eventName == 'evaluation.saturation' and measurement > 0.8"
  }
}

resource "azurerm_monitor_scheduled_query_rules_alert_v2" "evaluation" {
  for_each = local.evaluation_active ? local.evaluation_queries : {}

  name                  = "alert-evaluation-${each.key}"
  resource_group_name   = azurerm_resource_group.apps.name
  location              = var.environment.location
  scopes                = [module.monitoring.workspace_id]
  description           = local.evaluation_alert
  severity              = contains(["purge", "heartbeat", "audit"], each.key) ? 0 : 2
  evaluation_frequency  = "PT1M"
  window_duration       = "PT5M"
  skip_query_validation = true
  tags                  = local.tags

  criteria {
    query                   = "${local.evaluation_events}| ${each.value}"
    time_aggregation_method = "Count"
    operator                = "GreaterThan"
    threshold               = 0
  }
  action {
    action_groups = [module.monitoring.action_group_id]
  }
}

# Total container size is a conservative upper bound on any 20 GiB logical partition.
resource "azurerm_monitor_metric_alert" "evaluation" {
  for_each = local.evaluation_active ? toset(["blob", "evaluation-control", "evaluation-records", "evaluation-audit"]) : toset([])

  name                = "alert-evaluation-${each.key}-bytes"
  resource_group_name = azurerm_resource_group.apps.name
  scopes              = [each.key == "blob" ? module.evaluation_storage[0].id : module.data_store.id]
  description         = local.evaluation_alert
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT1H"
  tags                = local.tags

  criteria {
    metric_namespace = each.key == "blob" ? "Microsoft.Storage/storageAccounts" : "Microsoft.DocumentDB/databaseAccounts"
    metric_name      = each.key == "blob" ? "UsedCapacity" : "DataUsage"
    aggregation      = "Average"
    operator         = "GreaterThan"
    threshold        = 0.8 * (each.key == "blob" ? 5 * pow(1024, 5) : 20 * pow(1024, 3))
    dynamic "dimension" {
      for_each = each.key == "blob" ? [] : [each.key]
      content {
        name     = "CollectionName"
        operator = "Include"
        values   = [dimension.value]
      }
    }
  }
  action {
    action_group_id = module.monitoring.action_group_id
  }
}
