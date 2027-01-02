locals {
  alert_description = "Owner: ${var.alerts.owner}. Runbook: ${var.alerts.runbook_url}"

  # Platform metric alerts per app. Metric names are verified on the first deployment (research R-18).
  metric_alerts = merge([
    for app, id in var.app_ids : {
      "${app}-5xx" = {
        app       = app, scope = id, metric = "Requests", aggregation = "Total", operator = "GreaterThan"
        threshold = var.alerts.http_5xx_count, dimension = true
      }
      "${app}-restarts" = {
        app       = app, scope = id, metric = "RestartCount", aggregation = "Total", operator = "GreaterThan"
        threshold = var.alerts.restart_count, dimension = false
      }
      "${app}-replicas" = {
        app       = app, scope = id, metric = "Replicas", aggregation = "Minimum", operator = "LessThan"
        threshold = 1, dimension = false
      }
      "${app}-cpu" = {
        app       = app, scope = id, metric = "CpuPercentage", aggregation = "Average", operator = "GreaterThan"
        threshold = var.alerts.cpu_percent, dimension = false
      }
      "${app}-memory" = {
        app       = app, scope = id, metric = "MemoryPercentage", aggregation = "Average", operator = "GreaterThan"
        threshold = var.alerts.memory_percent, dimension = false
      }
    }
  ]...)

  # Log-query alerts over the applications' structured events. The event fields are confirmed on the
  # first deployment (research R-18).
  query_alerts = {
    # The applications write this event after three failures of a dependency within a minute.
    dependency-failures = {
      query     = "ContainerAppConsoleLogs_CL | where Log_s has 'test.alert' | extend entry = parse_json(Log_s) | where tostring(entry['event']) == 'test.alert' and tostring(entry['reason_code']) == 'dependency_failures' | summarize Count = count()"
      threshold = 0
    }
    # A model counts as broken, or a conversation ended because no model answered (feature 740).
    model-failures = {
      query     = "ContainerAppConsoleLogs_CL | where Log_s has 'test.alert' | extend entry = parse_json(Log_s) | where tostring(entry['event']) == 'test.alert' and tostring(entry['reason_code']) in ('model_broken', 'service_unavailable') | summarize Count = count()"
      threshold = 0
    }
    # More than 20 % of at least 10 handovers refused (feature 007, FR-019).
    handover-failures = {
      query     = "ContainerAppConsoleLogs_CL | where Log_s has 'test.handover' | extend entry = parse_json(Log_s) | where tostring(entry['event']) == 'test.handover' | summarize total = count(), failed = countif(tostring(entry['outcome']) == 'failure') | where total >= 10 and todouble(failed) / total > 0.2 | summarize Count = count()"
      threshold = 0
    }
    # Any failed test whose slot took more than 30 s to free (feature 008, SC-001); runbook
    # section "slow-slot-release".
    slow-slot-release = {
      query     = "ContainerAppConsoleLogs_CL | where Log_s has 'slot_release_seconds' | extend entry = parse_json(Log_s) | where tostring(entry['measurement']) == 'slot_release_seconds' | where todouble(entry['value']) > 30 | summarize Count = count()"
      threshold = 0
    }
  }
}

resource "azurerm_log_analytics_workspace" "this" {
  name                = var.workspace_name
  resource_group_name = var.resource_group_name
  location            = var.location
  sku                 = "PerGB2018"
  retention_in_days   = var.retention_days
  daily_quota_gb      = var.daily_cap_gb
  tags                = var.tags
}

resource "azurerm_application_insights" "this" {
  name                = "appi-${var.workspace_name}"
  resource_group_name = var.resource_group_name
  location            = var.location
  workspace_id        = azurerm_log_analytics_workspace.this.id
  application_type    = "web"
  tags                = var.tags
}

resource "azurerm_monitor_action_group" "this" {
  name                = var.action_group.name
  short_name          = var.action_group.short_name
  resource_group_name = var.resource_group_name
  tags                = var.tags

  dynamic "email_receiver" {
    for_each = var.action_group.email_receivers

    content {
      name          = email_receiver.key
      email_address = email_receiver.value
    }
  }
}

# Azure has no budget for a single resource, so it belongs to the group and counts one account.
# It only informs: it stops nothing.
resource "azurerm_consumption_budget_resource_group" "models" {
  count = var.monthly_model_budget == null ? 0 : 1

  name              = "budget-models"
  resource_group_id = var.resource_group_id
  amount            = var.monthly_model_budget
  time_grain        = "Monthly"

  time_period {
    start_date = formatdate("YYYY-MM-01'T'00:00:00'Z'", plantimestamp())
  }

  filter {
    dimension {
      name   = "ResourceId"
      values = [var.model_account_id]
    }
  }

  dynamic "notification" {
    for_each = [80, 100]

    content {
      enabled        = true
      threshold      = notification.value
      threshold_type = "Actual"
      operator       = "GreaterThanOrEqualTo"
      contact_groups = [azurerm_monitor_action_group.this.id]
    }
  }

  lifecycle {
    # The start is the month in which the budget was created. A later month must not replace it.
    ignore_changes = [time_period]
  }
}

resource "azurerm_monitor_metric_alert" "this" {
  for_each = local.metric_alerts

  name                = "alert-${each.key}"
  resource_group_name = var.resource_group_name
  scopes              = [each.value.scope]
  description         = local.alert_description
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT15M"
  tags                = var.tags

  criteria {
    metric_namespace = "Microsoft.App/containerApps"
    metric_name      = each.value.metric
    aggregation      = each.value.aggregation
    operator         = each.value.operator
    threshold        = each.value.threshold

    dynamic "dimension" {
      for_each = each.value.dimension ? [1] : []

      content {
        name     = "statusCodeCategory"
        operator = "Include"
        values   = ["5xx"]
      }
    }
  }

  action {
    action_group_id = azurerm_monitor_action_group.this.id
  }
}

resource "azurerm_monitor_scheduled_query_rules_alert_v2" "this" {
  for_each = local.query_alerts

  name                 = "alert-${each.key}"
  resource_group_name  = var.resource_group_name
  location             = var.location
  scopes               = [azurerm_log_analytics_workspace.this.id]
  description          = local.alert_description
  severity             = 2
  evaluation_frequency = "PT5M"
  window_duration      = "PT15M"
  # ContainerAppConsoleLogs_CL is created on the first log ingestion, after the apps exist.
  skip_query_validation = true
  tags                  = var.tags

  criteria {
    query                   = each.value.query
    time_aggregation_method = "Total"
    metric_measure_column   = "Count"
    operator                = "GreaterThan"
    threshold               = each.value.threshold
  }

  action {
    action_groups = [azurerm_monitor_action_group.this.id]
  }
}

moved {
  from = azurerm_monitor_scheduled_query_rules_alert_v2.this["record-drops"]
  to   = azurerm_monitor_scheduled_query_rules_alert_v2.records[0]
}

resource "azurerm_monitor_scheduled_query_rules_alert_v2" "records" {
  count = var.records_enabled ? 1 : 0

  lifecycle {
    prevent_destroy = true
  }

  name                  = "alert-record-drops"
  resource_group_name   = var.resource_group_name
  location              = var.location
  scopes                = [azurerm_log_analytics_workspace.this.id]
  description           = local.alert_description
  severity              = 2
  evaluation_frequency  = "PT5M"
  window_duration       = "PT15M"
  skip_query_validation = true
  tags                  = var.tags

  criteria {
    query                   = "ContainerAppConsoleLogs_CL | extend entry = parse_json(Log_s) | where tostring(entry['service']) == 'caller-runtime' and tostring(entry['event']) == 'conversation_record.write' and tostring(entry['reason_code']) == 'dropped' | summarize by bin(TimeGenerated, 5m) | summarize Count = count()"
    time_aggregation_method = "Total"
    metric_measure_column   = "Count"
    operator                = "GreaterThan"
    threshold               = 1
  }

  action {
    action_groups = [azurerm_monitor_action_group.this.id]
  }
}
