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
          | where eventName startswith 'recording.'
          | summarize firstFailure = minif(TimeGenerated, reason == 'audit_unavailable'), arg_max(TimeGenerated, reason) by tostring(entry.correlation_id)
          | where reason == 'audit_unavailable' and firstFailure <= ago(5m)
          | summarize Count = count()
        KQL
    }
    pending = {
      window = "PT1H"
      query  = <<-KQL
          | where eventName == 'recording.run_deleted' and (toint(entry.owner_pending) == 1 or reason in ('pending', 'delete_run'))
          | summarize firstSeen = min(TimeGenerated), progressed = maxif(TimeGenerated, toint(entry.progress) == 1), finished = countif(reason == 'delete_run') by tostring(entry.run_ref)
          | where finished == 0 and coalesce(progressed, firstSeen) <= ago(5m)
          | summarize Count = count()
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
