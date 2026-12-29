# Tasks: The approver sees what a deployment changes

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not
here. The maintainer asked for two tasks at most.

## Phase 1: User Story 1 - See what will change before approving (P1)

**Goal**: The job summary shows the numbers, the addresses and the names of changed
settings, and never a value.

**Independent test**: The tests of T001.

- [X] T001 [US1] Reproduce FR-001 with `code/tools/tests/test_terraform_delivery.py::test_the_plan_summary_shows_what_changes`; expected failure: the plan step writes no job summary; fix task T002
  This test runs the plan step with a plan that has every kind of change, a read, an unchanged object, a changed output, marked values (sensitive and ordinary) and marked names inside settings. It checks the first line, the list and that no mark is in the summary or the log (FR-001 to FR-004, FR-009, SC-001 to SC-003). A replacement needs an address from `REPLACEABLE` and a deletion one from `SWITCHED_GRANTS`, so that the plan isn't stopped.
  In the same file, add tests for: a stopped plan for each reason code, with the unchanged error (FR-006); no text if storing the plan fails; a plan with only outputs and one without changes; a setting that is known only after the deployment, also inside a nested block, next to an unchanged one whose `after_unknown` is an empty nested block; an update without a differing setting; an address with formatting characters, a line break or no text; more addresses than fit; an action that can't be interpreted; and a summary file that is missing or can't be written. The result with its total stays the same in all of them (FR-005).
  Check: `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_terraform_delivery.py` (from the quickstart) fails only in new tests, because the summary is missing. The existing tests pass unchanged, and so may the new ones for behavior that must stay.
- [X] T002 [US1] Fix FR-001 in `code/tools/scripts/terraform_delivery.py` as designed in the plan; rerun `code/tools/tests/test_terraform_delivery.py::test_the_plan_summary_shows_what_changes`
  Follow `data-model.md` for `PlanSummary.counts`, `PlanSummary.outputs`, `PlanSummary.address`, `PlanSummary.settings` and `PlanSummary.stopped`. Leave `plan_changes()` and all files in `.github/` as they are (FR-005). In the same commit, update the description at the top of the script and `docs/runbooks/terraform-delivery.md` with its diagram: what the summary shows and leaves out, how it differs from `changes`, stopped plans, and deleting the run if a value ever appears (FR-008). Add one row to the threat table in `docs/security.md` for what the public summary shows.
  Check: the T001 command passes completely (SC-004), and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `ci.py test` (Project checks) pass before the push.

## Order

T001, then T002. Nothing runs in parallel. FR-007 needs no task, because it belongs to
the follow-up issue.
