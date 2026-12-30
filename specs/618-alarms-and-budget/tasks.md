# Tasks: Alarms that fire and a warning before the cost limit

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
`<check>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py check`,
`<terraform>` is `uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check`
and `<pattern>` is `python -m pytest -q tests/contract/test_alert_query.py`, once with
`uv run --directory code/backend --no-sync` and once with `uv run --directory code/management --no-sync`
before it. Module paths are below `code/infra/terraform/`.

## Phase 1: User Story 1 - A failing dependency raises an alarm (Priority: P1)

**Goal**: Repeated failures of a dependency raise the alarm in both applications.

**Independent test**: Apply the alarm's query to a line that each application really logged.

- [ ] T001 [US1] Reproduce FR-001 with `code/backend/tests/contract/test_alert_query.py::test_repeated_dependency_failures_match_the_alarm`; expected failure: the count is 0, although the application logged `test.alert` with `dependency_failures`; fix task T002
  Add the helper `code/contracts/alert_query.py` (step 5 of the plan, FR-006) with a short section in `code/contracts/README.md`, like the other helpers there. It reads the query of `dependency-failures` from `modules/monitoring/main.tf`, understands `where` with `has` and with `tostring(entry['name']) == 'value'`, both joined by `and`, `extend entry = parse_json(Log_s)` and `summarize Count = count()`, and raises an error for anything else. In the backend and in `code/management/tests/contract/test_alert_query.py`, create the real `Telemetry`, report three unavailable results and take the line from the log. Also expect no match for one single failure, a success, and `test.alert` with `cleanup_uncertain` and `latency_high`, and an error for an unknown step.
  Check: `<pattern>` fails in both applications for this reason only.
- [ ] T002 [US1] Fix FR-001 in `modules/monitoring/main.tf` with the query and threshold of step 1 of the plan (`data-model.md`, `DependencyAlarm.threshold`); rerun `code/backend/tests/contract/test_alert_query.py::test_repeated_dependency_failures_match_the_alarm`
  Remove `dependency_count` from `modules/monitoring/variables.tf`. Expect the threshold, the 15 minutes and the unchanged other alarms in `modules/monitoring/tests/monitoring.tftest.hcl`. Update the row `dependency failures` and "Operating the alerts" in `docs/runbooks/monitoring.md`, including that one event can send up to three e-mails, and the README of the module.
  Check: `<pattern>` passes in both applications, `<terraform>` and `<check>` pass.

## Phase 2: User Story 2 - A warning before the cost limit (Priority: P2)

**Goal**: An environment with a limit warns at 80 % and 100 % of the cost of its models.

**Independent test**: Plan an environment with and without a limit.

- [ ] T003 [US2] Add the optional budget to `modules/monitoring/main.tf` and `variables.tf` and wire it in `app_environment/monitoring.tf` and `variables.tf`, step 3 of the plan and the [contract](contracts/environment-setting.md) (FR-003 to FR-005; `data-model.md`: `Setting.monthly_model_budget`, `Budget.amount`, `Budget.filter`, `Budget.notifications`, `Budget.start`)
  Tests first: in `modules/monitoring/tests/monitoring.tftest.hcl` no budget without the setting, one with 50 (amount, month, first day of the month, one resource in the filter, two messages to the action group), and 0 and a negative number refused. In `app_environment/tests/composition.tftest.hcl` none by default, and with 50 the filter is the account of the model access and the scope is the resource group. In `code/tools/tests/test_validate_environment.py`, the setting is accepted and a misspelled name in `monitoring` gives `unknown_key`, which `code/tools/scripts/validate_environment.py` then checks. Don't change `int.tfvars.json`. Update `docs/runbooks/monitoring.md` (diagram, table, switching on and off, the check in the job summary, the currency, other costs aren't watched), item 4 in `docs/runbooks/evaluation.md` (the budget counts the models; the storage of evaluation stays a check by hand), the module overview in `docs/runbooks/platform.md` and the README of the module.
  Check: the new cases fail before the change, then `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_validate_environment.py`, `<terraform>` and `<check>` pass.

## Phase 3: User Story 3 - No alarm without an agreed target (Priority: P3)

**Goal**: The latency alarm is gone, and the protected deployment can remove it.

**Independent test**: Check a plan that deletes the latency alarm, and one that deletes another alarm.

- [ ] T004 [US3] Remove the latency alarm from `modules/monitoring/main.tf` and `variables.tf` and let `code/tools/scripts/terraform_delivery.py` delete it and a budget that is switched off, steps 2 and 4 of the plan (FR-002)
  Tests first, in `code/tools/tests/test_terraform_delivery.py`: each of the two addresses alone, both together and next to other changes are accepted. Replacing one of them, deleting any other alarm, the action group or the workspace, and a similar address without its key stay blocked. In `modules/monitoring/tests/monitoring.tftest.hcl`, expect exactly the three remaining log alarms and rename the run. Keep the constant and the branch apart from those of #594. Remove the row `latency` in `docs/runbooks/monitoring.md`, add the exception as the last one in `docs/runbooks/terraform-delivery.md` and update the README of the module.
  Check: `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_terraform_delivery.py`, `<terraform>` and `<check>` pass.

## Dependencies and execution order

T001 to T004, one after the other: they share the module, its tests and the runbook. T001 and
T002 are pushed together, so that the branch stays green. After T002 the most important case
is fixed. The deployment, the test alarm and the change of `int.tfvars.json` follow after the
merge and belong to the maintainer (see [quickstart](quickstart.md)).
