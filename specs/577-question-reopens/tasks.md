# Tasks: Questions about a run are closed on the next visit

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root, one at a time. Record observed results
in the ledger, not here.

## Phase 1: User Story 1 - No question that nobody asked for (P3)

**Goal**: A new visit shows no question of an earlier one.

**Independent test**: The three tests of T001.

- [X] T001 [US1] Reproduce `FR-001` with `code/management/tests/unit/test_quality_state.py::test_the_choice_to_record_is_off_each_time_the_question_opens`; expected failure: after a new visit the question before a run is still open; fix task T002
  Write one test for each question (FR-001, FR-002, FR-004; SC-001, SC-002). Extend the named test: with the question open, **Record the calls** on and a problem shown, a new visit has one more voice caller. The question is closed and the problem is gone. Asked for again, it shows the new number of calls, and recording is off. Add a short test to the same file: a new visit closes the question before a cancel. In `code/management/tests/browser/test_callers.py`, extend the test in which an editor runs all callers: reload while the question before a cancel is open, reach **Cancel run** again and go on as before.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_quality_state.py` must fail in exactly these two tests, and `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_callers.py -k runs_all_callers` in both rows, each because the question is still open. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.
- [ ] T002 [US1] Fix `FR-001` in `code/management/management_app/state/quality.py`; rerun `code/management/tests/unit/test_quality_state.py::test_the_choice_to_record_is_off_each_time_the_question_opens`
  Let `QualityState.load` close both questions and clear the problems, and give Simulated callers the event that closes its question as the first load event in `code/management/management_app/page_registry.py` (FR-001 to FR-004). Change nothing else. Say in `docs/management-frontend.md`, for Quality and for Simulated callers, that a new visit closes an open question, and name the new cases in `docs/testing.md`.
  Check: both test commands of T001 pass, `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_callers.py tests/browser/test_quality.py` passes, and the `ci.py check` command of T001 passes. By hand, each of the three questions is closed after a reload and after another page, and the run goes on. Project checks are green before merge.

## Dependencies and execution order

T001 must fail for the stated reason before T002 starts. No task runs in parallel.
