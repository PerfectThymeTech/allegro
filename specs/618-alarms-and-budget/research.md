# Research: alarms and budget

## R1. Which text the applications write

- **Decision**: read the JSON fields `event` and `reason_code` of the line.
- **Rationale**: both applications log with `json.dumps`, which puts a space after each colon.
  The old query had none. They write `test.alert` with `dependency_failures` after three
  `unavailable` results in a row within 60 seconds, at most once a minute for each kind of test.
- **Alternatives**: add the space to the old text (breaks again with the next change of the
  format); count every single failure (one short interruption would raise the alarm).

## R2. How a budget can count only the models

- **Decision**: a budget on the resource group with a filter on `ResourceId`.
- **Rationale**: Azure offers budgets for scopes such as a subscription or a resource group, not
  for one resource. Only budgets for these two scopes can write to an action group
  ([Microsoft](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets)).
  The provider documents the filter in its
  [budget resource](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs/resources/consumption_budget_resource_group).
- **Alternatives**: a filter on the service name (would include every other account of this
  service in the group); the whole resource group (rejected by the maintainer).
- The runtime reaches its text and live models, and so the judges and simulated callers, through
  `CALLER_TEXT_ENDPOINT` and `CALLER_LIVE_ENDPOINT`. Both use the name of this one account.

## R3. When the budget starts

- **Decision**: the first of the month of the plan, from `plantimestamp()`, and ignore later
  changes of the period.
- **Rationale**: Azure wants the first of a month within the current period, and another date
  replaces the budget. The stored plan holds the date, so apply uses the same one. The end is 10
  years later by default.
- **Alternatives**: a date in the environment file (a second setting, and the maintainer wants
  only the amount); the `time` provider (a new dependency for one date).
- A plan from the last day of a month that is applied in the next one may be refused. Plan again.

## R4. How the pattern is tested without Azure

- **Decision**: a small Python helper that applies the query as written in `main.tf`, for the
  few steps it uses, and refuses all others.
- **Rationale**: the test must use the real pattern and a real line. It fails with the old query.
- **Alternatives**: a full Kusto emulator (large, a new container in CI); a copy of the query in
  the test (would not notice a change).
- It doesn't prove that Azure reads the query the same way. The handover alarm already uses the
  same steps.

## R5. What only Azure can show

These points can't be settled before the deployment. The plan names what to do for each:

- whether the filter matches the booked cost of the models,
- whether Azure accepts a new amount for a budget that started months ago,
- whether `int` is billed in euros,
- whether the identity of the deployment may write budgets.
