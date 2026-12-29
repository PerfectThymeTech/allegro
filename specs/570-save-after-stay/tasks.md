# Tasks: "Stay" in the question about unsaved changes keeps the page usable

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - Stay and go on (P1)

**Goal**: One attempt to leave asks once, and the page stays usable.

**Independent test**: The regression test of T001.

- [ ] T001 [US1] Reproduce `FR-011` with `code/management/tests/browser/test_judges.py::test_an_answer_during_the_question_does_not_ask_again_or_break_the_page`; expected failure: for a typed change the question comes a second time, and for a save the error page replaces the page; fix task T002
  Add the test on Judges with two rows, a typed change and a save (FR-001 to FR-003; SC-001). Hold back the server's messages as `test_a_change_without_an_answer_is_not_lost_without_a_question` does. Wait until the answer is held, follow a link, release the messages while the question is open, and stay. Then the address and the text are the same, a further change can be saved, and exactly one question came. Order the steps by conditions, use no fixed pause, and change no existing test in this task.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_judges.py -k during_the_question` must fail in both rows for the stated reason, not in setup. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.
- [ ] T002 [US1] Fix `FR-011` in `code/management/management_app/components/evaluation_page.py`; rerun `code/management/tests/browser/test_judges.py::test_an_answer_during_the_question_does_not_ask_again_or_break_the_page`
  Keep the handled attempt to leave in a reference and do nothing when the effect runs again with the same one (FR-001 to FR-005). Change nothing else in the component or on the pages. Say in `docs/management-frontend.md`, for Judges and Simulated callers, that one attempt to leave asks once, also when an answer arrives meanwhile, and add the test to the `test_judges.py` row of `docs/testing.md`.
  Check: the T001 command passes in both rows, and the `ci.py check` command of T001 passes.

## Phase 2: The failure of the existing test

- [ ] T003 In `code/management/tests/browser/test_judges.py`, let `test_a_change_without_an_answer_is_not_lost_without_a_question` tell the page and the state of the save button when the click on it runs into its time limit (FR-006; SC-002, SC-003). Give each of the two pages and the three states (missing, disabled, enabled) its own failing line with a text that says it, because CI shows only the line. Leave the time limits and the number of tries as they are.
  Check: the test passes in both rows. With the button made missing, disabled and covered for a moment on each page, `pytest_summary` reports six different lines; undo that afterwards. The `ci.py check` command of T001 passes.

## Phase 3: Verification

- [ ] T004 Verify both pages (FR-002 to FR-005; SC-001, SC-002): run `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_judges.py tests/browser/test_callers.py`. Repeat the T001 test 10 times. Without the checks of #477 in the leave guard and the leave question, the existing test must still fail; undo that afterwards. Then hold back the answers by hand and try what the regression test leaves out: both cases on Simulated callers, a second link after "stay", and leaving while an answer arrives, on both pages. Add no test for these.
  Check: all tests and 10 of 10 repeats pass, each manual try matches the spec, and Project checks are green before merge.

## Dependencies and execution order

T001 must fail for the stated reason before T002 starts. T003 follows T002, and
T004 comes last. No task runs in parallel.
