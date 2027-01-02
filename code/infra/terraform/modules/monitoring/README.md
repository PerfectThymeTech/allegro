# monitoring

Creates the Log Analytics workspace, a workspace-based Application Insights component, an action group,
the alerts for the container apps and an optional budget for the models.

## Purpose

Container logs and metrics go to the workspace. Alerts cover platform signals (5xx requests, restarts,
replicas below one, CPU, memory) and log-query alerts over the applications' structured events for
dependency failures, model failures, handovers and slot releases (Constitution Principle VII). Tests apply the query
for dependency failures to real log lines of both applications, and the one for model failures to those of the runtime
([alert_query.py](../../../../contracts/alert_query.py)).

## Inputs

See [variables.tf](variables.tf). Every alert needs an owner and an https runbook link, or validation
fails. Retention is 30 to 730 days.
`monthly_model_budget` has no default, and without it no budget is planned. With it, the action group
hears when the actual cost of `model_account_id` reaches 80 % and 100 % in a month. The budget stops
nothing and counts no other cost. See
[Cost warning for the models](../../../../../docs/runbooks/monitoring.md#cost-warning-for-the-models).
`records_enabled` defaults to false and controls only the optional conversation metadata
drop alert, which exists together with the storage, also while the runtime doesn't record. The
four other log alerts are independent. An existing drop alert moves to a protected instance, and a
plan that would delete it fails. See [roll back or restore](../../../../../docs/runbooks/conversation-records.md#roll-back-or-restore).

## Outputs

See [outputs.tf](outputs.tf): workspace, Application Insights, action group, alert names and the budget.

## Behavior and failure

The metric names and the event fields in the log queries are confirmed on the first deployment
(research R-18) and the thresholds are tuned there. Alert delivery is tested with an action group test
notification by the environment check.
The budget starts in the month of the plan that creates it; later plans keep that start.

## Security assumptions

Logs exclude sensitive call content by default (FR-033). A private link scope for the workspace is added
by the root.

## References

- [Container Apps monitoring](https://learn.microsoft.com/azure/container-apps/observability)
- [Azure Monitor alerts](https://learn.microsoft.com/azure/azure-monitor/alerts/alerts-overview)
- [Azure budgets](https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-acm-create-budgets)
