# Implementation Plan: Alarms that fire and a warning before the cost limit

**Branch**: `copilot/fix-alarm-dependency-failures` | **Date**: 2026-12-30 | **Spec**: [#618](spec.md)

## Summary

The dependency alarm gets a query for the event that both applications already write, and
a test in each application applies that query to a line the application really logged. The
latency alarm goes. The monitoring module can add one monthly budget for the account with
the models, which writes to the existing action group. The protected delivery learns to
delete exactly the old alarm and a budget that is switched off.

Rationale: The applications, the action group and the delivery already do most of the work, so small changes at the places that own these things are enough. No application code, provider or service is added.

Checks: The new tests fail before the change and pass after it: the pattern tests of both applications, the runs of `monitoring.tftest.hcl` and `composition.tftest.hcl`, and the tests of the delivery and of the environment check in `code/tools/tests/`. `ci.py check`, `ci.py test`, the Terraform verification, Project checks and CodeQL pass.

Evidence: {"track":"high-risk","reason":"intentChanged, interface, data, destructive","required":["spec","ledger","scope","expected outcome","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Terraform 1.17.2 with the locked `azurerm` provider, Python 3.14, pytest and `terraform
test`. No new dependency, provider or stored application data. Language, framework, hosting
and storage stay as they are.

## Design

**1. The dependency alarm (FR-001).** The query follows the one for handovers:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has 'test.alert'
| extend entry = parse_json(Log_s)
| where tostring(entry['event']) == 'test.alert' and tostring(entry['reason_code']) == 'dependency_failures'
| summarize Count = count()
```

It reads fields instead of text, so spaces no longer matter. The threshold is 0, so the
first event fires. The name, the 15 minutes and the check every 5 minutes stay.

**2. The latency alarm (FR-002).** `latency` leaves `query_alerts`. `latency_ms` and
`dependency_count` leave the type of the module's `alerts`. No environment file can set
either of them, so no file changes.

**3. The budget (FR-003 to FR-005).** `azurerm_consumption_budget_resource_group.models` in
the `monitoring` module, planned only if the environment file has
`monitoring.monthly_model_budget`:

- This one number is the amount and the switch. It has no default, and zero or less is refused.
- The scope is the resource group, because Azure has no budget for a single resource. A
  filter on `ResourceId` with the account of `module.model_access` limits it to the models.
- Two notifications for actual cost, at 80 % and 100 %, go to the existing action group.
- The budget starts on the first of the month in which it is planned. `ignore_changes` on
  the period keeps later months from replacing it.

The environment check (`validate_environment.py`) refuses an unknown name in `monitoring`, as it
already does for the models. Terraform would drop it silently, and no warning would ever come.
The setting and its effect are in the [contract](contracts/environment-setting.md).

**4. The delivery (FR-002, Q3).** A constant `MONITORING_REMOVABLE` in
`terraform_delivery.py` holds the addresses of the latency alarm and the budget.
`plan_changes` gets its own branch that accepts deleting them, also next to other changes.
Replacing one of them, or deleting any other alarm, stays blocked. The constant comes right
after `SWITCHED_GRANTS` and the branch before the existing one for grants, so #594 and this
change touch different lines. Only the docstring and the number of exceptions in the runbook
can conflict.

**5. The proof (FR-006).** `code/contracts/alert_query.py` reads the query of an alarm from
the module and applies it to log lines. Both applications already load shared test data from
this folder. It knows only the few steps that this query uses and raises an error for
anything else, so a later query can't pass by mistake. In each application a test creates the
real `Telemetry`, reports three failures and takes the line from its log.

**6. Documents (FR-007).** `docs/runbooks/monitoring.md` (diagram, table, how to switch the
budget on and off, what it doesn't watch, and that the alarm names one of three reasons),
`docs/runbooks/evaluation.md` (the agreed limit now points to the budget, and the storage of
evaluation stays a check by hand), `docs/runbooks/platform.md` (the overview of the modules),
`docs/runbooks/terraform-delivery.md` (the exception, last in the list) and the READMEs of the
module and of `code/contracts`.

The [research](research.md) has the sources and rejected alternatives.

## Risk and delivery

Impact: The next deployment of `int` changes the dependency alarm and deletes the latency alarm. It creates no budget. One event can send up to three e-mails, because the rule looks at 15 minutes every 5 minutes, as the other log alarms do. An application repeats the event at most once a minute for each kind of test. No access, data or running service changes.

Rollout: After the merge, a maintainer deploys `app_environment` in `int` and sends the test alarm with `check_environment.py --test-alert`. A separate change then sets `monthly_model_budget` to 50 in `int.tfvars.json`, and its plan has to list the budget as added.

Success and failure checks: The plan of the first deployment destroys only the latency alarm, and the test alarm arrives. After the second one, the budget in the portal shows a current cost above 0 once the models were used. A failure is any other deletion in the plan, a missing e-mail, or a budget that stays at 0.

Recovery: Revert the commit and deploy again; Terraform creates the old alarm anew, and nothing stored is lost. If a budget exists, take the setting out and deploy before the revert. If Azure refuses a changed amount, remove the budget in one deployment and create it in the next.

## Threats and cost

| Risk | Answer | What remains |
| --- | --- | --- |
| The setting is misspelled, and no budget comes | The environment check refuses the name in CI, and the runbook says to look for the budget in the job summary | None known |
| A later month changes the start and replaces the budget | `ignore_changes` on the period | No test can move the date. If it happened, the delivery would block the replacement |
| The filter doesn't match how Azure books the models | The runbook says to compare the budget with the cost of the account | Can only be seen in Azure |
| `int` isn't billed in euros | The runbook says that the number is in the currency of the bill | A person has to check it once |
| The deployment may not write budgets | The apply fails with an error, and nothing else is lost | Contributor includes the right; the role of `int` isn't documented |
| The exception lets too much be deleted | Two exact addresses, with tests for a replacement and for other alarms | None known |

Cost: none expected. The budget only watches and stops nothing, and there is one log alarm fewer.

## Constitution Check

Checked before and after the design; no violations.

- **VII**: errors, restarts, handovers and dependency failures keep an alarm with a threshold,
  an owner and a runbook. The latency alarm never fired and has no agreed target, and the
  maintainer decided to remove it. Latency stays in the logs and in `latency_high`. The test
  alarm after the deployment shows that alarms arrive.
- **VIII**: everything is in Terraform with the pinned versions. Impact and recovery are above.
  A deletion passes only for two exact addresses in a plan that a person reviews.
- **IX**: the tests are written first and seen to fail. The pattern tests also fail with the
  old query.
- **III**: the runbooks and their diagram change in the same commits as the code.
- **X**: Standard is proposed, and the approver decides. No right, trust or handling of
  sensitive data changes, and a revert undoes everything. The harness asks for high-risk
  evidence because an alarm is deleted, so risks, cost and recovery are above.
- **XI, XIII, XIV**: a person approves before any code. No shared asset changes. Separate
  agents review it, and a person merges it.
- **XVI**: one resource, one constant, one branch and one test helper.
- Not affected: I, II, IV to VI, XV, XVII, XVIII. XII is retired.

## Project Structure

```text
code/infra/terraform/modules/monitoring/       # query, budget, inputs, tests, README
code/infra/terraform/app_environment/          # setting, wiring and tests
code/tools/scripts/terraform_delivery.py       # the exception for two deletions
code/tools/tests/test_terraform_delivery.py    # its tests
code/tools/scripts/validate_environment.py     # refuses unknown names in monitoring
code/tools/tests/test_validate_environment.py  # its tests
code/contracts/alert_query.py                  # applies the query to a log line, with its README entry
code/backend/tests/contract/test_alert_query.py
code/management/tests/contract/test_alert_query.py
docs/runbooks/                                 # monitoring, evaluation, platform, terraform-delivery
```
