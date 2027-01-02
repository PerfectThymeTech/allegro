mock_provider "azurerm" {}

variables {
  workspace_name      = "log-test"
  resource_group_name = "rg-apps"
  location            = "swedencentral"
  retention_days      = 30
  daily_cap_gb        = 1
  action_group = {
    name            = "ag-test"
    short_name      = "agtest"
    email_receivers = { operations = "operations@example.invalid" }
  }
  alerts = {
    owner          = "platform-team"
    runbook_url    = "https://example.invalid/docs/runbooks/monitoring.md"
    http_5xx_count = 5
    restart_count  = 3
    cpu_percent    = 80
    memory_percent = 80
  }
  app_ids = {
    runtime    = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-apps/providers/Microsoft.App/containerApps/ca-runtime"
    management = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-apps/providers/Microsoft.App/containerApps/ca-management"
  }
  resource_group_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-apps"
  model_account_id  = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-apps/providers/Microsoft.CognitiveServices/accounts/aif-test"
}

run "workspace_has_retention_and_a_daily_cap" {
  command = plan

  assert {
    condition     = azurerm_log_analytics_workspace.this.retention_in_days == 30 && azurerm_log_analytics_workspace.this.daily_quota_gb == 1
    error_message = "Retention and the daily cap must follow the configuration."
  }
}

run "platform_metric_alerts_per_app" {
  command = plan

  assert {
    condition     = length(azurerm_monitor_metric_alert.this) == 10
    error_message = "Each app needs 5xx, restart, replica, CPU and memory alerts."
  }

  assert {
    condition     = azurerm_monitor_metric_alert.this["runtime-replicas"].criteria[0].threshold == 1 && azurerm_monitor_metric_alert.this["runtime-replicas"].criteria[0].operator == "LessThan"
    error_message = "The replica alert must fire below one replica."
  }

  assert {
    condition     = azurerm_monitor_metric_alert.this["management-5xx"].criteria[0].threshold == 5 && azurerm_monitor_metric_alert.this["management-cpu"].criteria[0].threshold == 80
    error_message = "Thresholds must follow the configuration."
  }
}

run "log_query_alerts_cover_dependency_and_model_failures_handovers_and_slot_releases" {
  command = plan

  assert {
    condition     = toset(keys(azurerm_monitor_scheduled_query_rules_alert_v2.this)) == toset(["dependency-failures", "handover-failures", "model-failures", "slow-slot-release"]) && length(azurerm_monitor_scheduled_query_rules_alert_v2.records) == 0
    error_message = "Expect exactly these four log alerts and no metadata alert by default."
  }

  assert {
    condition = (
      azurerm_monitor_scheduled_query_rules_alert_v2.this["dependency-failures"].criteria[0].threshold == 0 &&
      azurerm_monitor_scheduled_query_rules_alert_v2.this["dependency-failures"].criteria[0].operator == "GreaterThan" &&
      azurerm_monitor_scheduled_query_rules_alert_v2.this["dependency-failures"].criteria[0].time_aggregation_method == "Total" &&
      azurerm_monitor_scheduled_query_rules_alert_v2.this["dependency-failures"].criteria[0].metric_measure_column == "Count" &&
      azurerm_monitor_scheduled_query_rules_alert_v2.this["dependency-failures"].window_duration == "PT15M"
    )
    error_message = "The first repeated dependency failure in 15 minutes must alert. The rule adds up the column Count: the query returns one row even without a failure."
  }

  assert {
    condition     = azurerm_monitor_scheduled_query_rules_alert_v2.this["handover-failures"].criteria[0].threshold == 0
    error_message = "Handover failures alert as soon as the query returns a row."
  }

  assert {
    condition     = azurerm_monitor_scheduled_query_rules_alert_v2.this["slow-slot-release"].criteria[0].threshold == 0 && strcontains(azurerm_monitor_scheduled_query_rules_alert_v2.this["slow-slot-release"].criteria[0].query, "todouble(entry['value']) > 30") && azurerm_monitor_scheduled_query_rules_alert_v2.this["slow-slot-release"].window_duration == "PT15M"
    error_message = "Any slot release above 30 s in 15 minutes must alert (SC-001)."
  }

  assert {
    condition     = alltrue([for a in azurerm_monitor_scheduled_query_rules_alert_v2.this : a.skip_query_validation])
    error_message = "Log alerts must not require the console log table, which exists only after the first logs arrive."
  }
}

run "record_drops_alert_only_across_multiple_bins" {
  command = plan
  variables {
    records_enabled = true
  }

  override_resource {
    target          = azurerm_monitor_action_group.this
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-apps/providers/Microsoft.Insights/actionGroups/ag-test"
    }
  }

  assert {
    condition = alltrue([
      for fragment in [
        "parse_json(Log_s)", "tostring(entry['service']) == 'caller-runtime'",
        "tostring(entry['event']) == 'conversation_record.write'",
        "tostring(entry['reason_code']) == 'dropped'",
        "summarize by bin(TimeGenerated, 5m) | summarize Count = count()"
      ] : strcontains(azurerm_monitor_scheduled_query_rules_alert_v2.records[0].criteria[0].query, fragment)
    ])
    error_message = "Count distinct runtime drop bins, not attempts, isolated bursts or reads."
  }

  assert {
    condition = (
      azurerm_monitor_scheduled_query_rules_alert_v2.records[0].criteria[0].operator == "GreaterThan" &&
      azurerm_monitor_scheduled_query_rules_alert_v2.records[0].criteria[0].threshold == 1 &&
      azurerm_monitor_scheduled_query_rules_alert_v2.records[0].window_duration == "PT15M" &&
      azurerm_monitor_scheduled_query_rules_alert_v2.records[0].evaluation_frequency == "PT5M" &&
      azurerm_monitor_scheduled_query_rules_alert_v2.records[0].skip_query_validation &&
      strcontains(azurerm_monitor_scheduled_query_rules_alert_v2.records[0].description, var.alerts.owner) &&
      strcontains(azurerm_monitor_scheduled_query_rules_alert_v2.records[0].description, var.alerts.runbook_url) &&
      contains(one(azurerm_monitor_scheduled_query_rules_alert_v2.records[0].action).action_groups, azurerm_monitor_action_group.this.id)
    )
    error_message = "Notify the configured action group for two or more affected bins in fifteen minutes."
  }
}

run "every_alert_carries_the_owner_and_runbook" {
  command = plan

  assert {
    condition     = alltrue([for a in azurerm_monitor_scheduled_query_rules_alert_v2.this : strcontains(a.description, var.alerts.owner) && strcontains(a.description, var.alerts.runbook_url)])
    error_message = "Each log alert must name its owner and runbook."
  }

  assert {
    condition     = alltrue([for a in azurerm_monitor_metric_alert.this : strcontains(a.description, "platform-team") && strcontains(a.description, "https://example.invalid/docs/runbooks/monitoring.md")])
    error_message = "Each alert must name its owner and runbook."
  }
}

run "alert_without_owner_is_rejected" {
  command = plan

  variables {
    alerts = {
      owner          = " "
      runbook_url    = "https://example.invalid/docs/runbooks/monitoring.md"
      http_5xx_count = 5
      restart_count  = 3
      cpu_percent    = 80
      memory_percent = 80
    }
  }

  expect_failures = [var.alerts]
}

run "alert_without_runbook_url_is_rejected" {
  command = plan

  variables {
    alerts = {
      owner          = "platform-team"
      runbook_url    = "docs/runbooks/monitoring.md"
      http_5xx_count = 5
      restart_count  = 3
      cpu_percent    = 80
      memory_percent = 80
    }
  }

  expect_failures = [var.alerts]
}

run "no_budget_without_an_amount" {
  command = plan

  assert {
    condition     = length(azurerm_consumption_budget_resource_group.models) == 0 && output.model_budget == null
    error_message = "An environment without monthly_model_budget must plan no budget."
  }
}

run "the_budget_watches_only_the_models" {
  command = plan

  variables {
    monthly_model_budget = 50
  }

  override_resource {
    target          = azurerm_monitor_action_group.this
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-apps/providers/Microsoft.Insights/actionGroups/ag-test"
    }
  }

  assert {
    condition = (
      azurerm_consumption_budget_resource_group.models[0].amount == 50 &&
      azurerm_consumption_budget_resource_group.models[0].time_grain == "Monthly" &&
      can(regex("^[0-9]{4}-[0-9]{2}-01T00:00:00Z$", one(azurerm_consumption_budget_resource_group.models[0].time_period).start_date))
    )
    error_message = "The budget must have the configured amount for a month and start on its first day."
  }

  assert {
    condition = (
      azurerm_consumption_budget_resource_group.models[0].resource_group_id == var.resource_group_id &&
      length(one(azurerm_consumption_budget_resource_group.models[0].filter).tag) == 0 &&
      one(one(azurerm_consumption_budget_resource_group.models[0].filter).dimension).name == "ResourceId" &&
      one(one(one(azurerm_consumption_budget_resource_group.models[0].filter).dimension).values) == var.model_account_id
    )
    error_message = "The budget must count only the account with the models."
  }

  assert {
    condition = (
      length(azurerm_consumption_budget_resource_group.models[0].notification) == 2 &&
      toset([for n in azurerm_consumption_budget_resource_group.models[0].notification : n.threshold]) == toset([80, 100]) &&
      alltrue([
        for n in azurerm_consumption_budget_resource_group.models[0].notification :
        n.enabled && n.threshold_type == "Actual" && n.operator == "GreaterThanOrEqualTo" &&
        one(n.contact_groups) == azurerm_monitor_action_group.this.id
      ])
    )
    error_message = "The action group must hear of the actual cost at 80 % and at 100 %."
  }
}

run "a_budget_of_zero_is_rejected" {
  command = plan

  variables {
    monthly_model_budget = 0
  }

  expect_failures = [var.monthly_model_budget]
}

run "a_negative_budget_is_rejected" {
  command = plan

  variables {
    monthly_model_budget = -50
  }

  expect_failures = [var.monthly_model_budget]
}

run "retention_outside_range_is_rejected" {
  command = plan

  variables {
    retention_days = 7
  }

  expect_failures = [var.retention_days]
}
