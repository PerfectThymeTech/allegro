# monitoring

Creates the Log Analytics workspace, a workspace-based Application Insights component, an action group
and the alerts for the container apps.

## Purpose

Container logs and metrics go to the workspace. Alerts cover platform signals (5xx requests, restarts,
replicas below one, CPU, memory) and log-query alerts over the applications' structured events for
dependency failures and latency (Constitution Principle VII). The query for dependency failures is
applied to real log lines of both applications in their tests
([alert_query.py](../../../../contracts/alert_query.py)).

## Inputs

See [variables.tf](variables.tf). Every alert needs an owner and an https runbook link, or validation
fails. Retention is 30 to 730 days.
`records_enabled` defaults to false and controls only the optional conversation metadata
drop alert, which exists together with the storage, also while the runtime doesn't record. The
four existing log alerts are independent. An existing drop alert moves to a protected instance, and a
plan that would delete it fails. See [roll back or restore](../../../../../docs/runbooks/conversation-records.md#roll-back-or-restore).

## Outputs

See [outputs.tf](outputs.tf): workspace, Application Insights, action group and alert names.

## Behavior and failure

The metric names and the event fields in the log queries are confirmed on the first deployment
(research R-18) and the thresholds are tuned there. Alert delivery is tested with an action group test
notification by the environment check.

## Security assumptions

Logs exclude sensitive call content by default (FR-033). A private link scope for the workspace is added
by the root.

## References

- [Container Apps monitoring](https://learn.microsoft.com/azure/container-apps/observability)
- [Azure Monitor alerts](https://learn.microsoft.com/azure/azure-monitor/alerts/alerts-overview)
