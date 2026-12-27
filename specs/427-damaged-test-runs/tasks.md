# Tasks: A damaged test run doesn't stop the others

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - The other runs go on (P1)

**Goal**: Damaged data affects only its own run or conversation.

**Independent test**: The regression tests of T001.

- [ ] T001 [US1] Reproduce `FR-007` with `code/management/tests/integration/test_evaluation_runs.py::test_a_damaged_run_doesnt_stop_the_others_after_a_restart`; expected failure: the runs after the damaged one never end, so the test times out; fix task T002
  The tests are on the branch. For this commit only, take the three source files of the plan from `203686a8`, before the fix (SC-001).
  Check: `uv run --project code/management --locked python -m pytest code/management/tests/integration/test_evaluation_runs.py code/management/tests/integration/test_judging.py -k "a_damaged_run_doesnt or a_damaged_answer_is" -q` must fail in all 4 cases: the damaged run after a restart and the damaged answer (`test_judging.py`) time out, and the two cases of the damaged run in **Try it** (`test_judging.py`) raise `EvaluationDamaged`.
- [ ] T002 [US1] Fix `FR-007` in `code/management/management_app/services/evaluation_runs.py`; rerun `code/management/tests/integration/test_evaluation_runs.py::test_a_damaged_run_doesnt_stop_the_others_after_a_restart`
  Restore that file, `code/management/management_app/services/judging.py` and `code/management/management_app/adapters/evaluation_run_store.py` unchanged from `26d48351` (FR-001 to FR-005). `docs/architecture.md` already describes the result.
  Check: `git diff 26d48351 -- code/management/management_app/services/evaluation_runs.py code/management/management_app/services/judging.py code/management/management_app/adapters/evaluation_run_store.py` is empty and the T001 command passes in all 4 cases. Then `uv run --project code/management --locked python -m pytest code/management/tests/integration/test_evaluation_runs.py code/management/tests/integration/test_judging.py -q` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` pass. For FR-005 these files include `test_nothing_is_sent_until_a_change_of_the_run_is_stored`, `test_a_result_waits_for_the_storage_without_another_question` and the end of the **Try it** test, where the store can't be reached.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. Project checks must be
green before merge.
