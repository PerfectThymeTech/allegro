# Tasks: A stopped worker no longer fails the Windows validation

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. In the first lines, `FR-002` is the one of spec 271.

## Phase 1: User Story 1 - Trust the Windows result (P1)

**Goal**: The worker check fails only when a worker survives.

**Independent test**: The regression test of T001.

- [X] T001 [US1] Reproduce `FR-002` with `code/tools/tests/test_smoke.py::test_worker_check_on_windows_waits_and_reports_a_survivor`; expected failure: the check compares the state `running` with a zombie at once instead of waiting; fix task T002
  Move the two lines of the check from `test_owned_command_reaps_workers_before_disposal` unchanged into `assert_stopped` in `code/tools/tests/process_checks.py`, and call it there. Call it in `test_outer_timeout_reaps_nested_editor_group_before_disposal` too, in place of the same two lines (FR-004). Add the regression test with its two cases: a worker that disappears within the limit, and one that survives it (SC-001).
  Check: `uv run --project code/tools --locked python -m pytest code/tools/tests/test_smoke.py -k "worker_check or reaps_workers or reaps_nested" -q` must fail in both cases of the new test with `AssertionError` in `assert_stopped`, and pass in the four cases of the worker test and in the nested test.
- [X] T002 [US1] Fix `FR-002` in `code/tools/tests/process_checks.py`; rerun `code/tools/tests/test_smoke.py::test_worker_check_on_windows_waits_and_reports_a_survivor`
  On Windows, wait at most five seconds for the process; elsewhere keep the zombie check (FR-001 to FR-003). The nested test gets the fix through the same function (FR-004). Leave `code/tools/tests/test_smoke.py` as it is in T001.
  Check: the T001 command passes in all seven cases. Then `uv run --project code/tools --locked python -m pytest code/tools/tests/test_smoke.py -q` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` pass, and `code/tools/scripts/ci.py` is unchanged on the branch.
- [X] T003 [US1] Confirm the four cases of `test_owned_command_reaps_workers_before_disposal` in one manual run of `.github/workflows/windows-validation.yml` on the pushed branch (SC-002)
  A session that can't start workflows asks a maintainer to start it and waits for that run. Record the run and the result of the step "Check source and tooling regressions" in the ledger.
  Check: that step passes. If the worker check fails with `TimeoutExpired`, stop: the cleanup is wrong, and its fix needs a changed design and a new approval.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 follows T002.
Project checks must be green before merge.
