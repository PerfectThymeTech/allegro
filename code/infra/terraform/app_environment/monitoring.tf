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
