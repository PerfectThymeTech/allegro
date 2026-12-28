# Tasks: Editor pages ask before a change made a moment ago is lost

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - Leave right after typing (P1)

**Goal**: The page asks before it discards a change that the server hasn't
answered yet.

**Independent test**: The regression test of T001.

- [X] T001 [US1] Reproduce `FR-011` with `code/management/tests/browser/test_judges.py::test_a_change_without_an_answer_is_not_lost_without_a_question`; expected failure: the page reloads without a question while the server's answer is held back; fix task T002
  Add the test at the end of the file, with today's configuration page and Judges as rows (FR-001 to FR-004; SC-001, SC-002). Use the existing hosts and helpers. Hold back the server's messages and type. A reload asks, and after "stay" the text is still there. A link asks on Judges and keeps the page; on today's page it doesn't ask, and the text is there on return. Let the messages through, type on, save, and wait until the page shows that it is saved; a reload then asks nothing. Order the steps by events and states, use no pause, and change no existing test.
  Check: `uv run --project code/management --locked python -m pytest code/management/tests/browser/test_judges.py -k without_an_answer -q` must fail in both rows for the stated reason, not in setup. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.
- [X] T002 [US1] Fix `FR-011` in `code/management/management_app/components/controls.py`; rerun `code/management/tests/browser/test_judges.py::test_a_change_without_an_answer_is_not_lost_without_a_question`
  Add the mark and set it in `useAllegroDraft` (FR-001, FR-003). Let `configuration_graph.py` listen for plain fields and check the mark before closing or reloading, and `evaluation_page.py` check it like `dirty` before a link, with `pending` unchanged (FR-002, FR-004). Put the server's value on the fields in `pages/agents.py`, `pages/studio_inspector/instructions.py` and `components/caller_editor.py`, and switch the mark off for the two fields that don't count today, in `pages/judges.py` and `components/caller_runs.py` (FR-005). Add no server change, setting, dependency or text. Say in `docs/management-frontend.md` for Judges and Simulated callers, and in `docs/configuration-guide.md` at **Test agent**, that a change counts from the first key, and add the test to the `test_judges.py` row of `docs/testing.md`.
  Check: the T001 command passes in both rows, and the `ci.py check` command of T001 passes.

## Phase 2: Verification

- [X] T003 Verify the four pages and the fields that don't count (FR-003, FR-005): run `uv run --project code/management --locked python -m pytest code/management/tests/unit/test_configuration_draft.py code/management/tests/unit/test_studio_toolbar.py -q`, and then, in a second process, `uv run --project code/management --locked python -m pytest code/management/tests/browser/test_judges.py code/management/tests/browser/test_callers.py code/management/tests/browser/test_session_caller.py code/management/tests/browser/test_studio.py code/management/tests/browser/test_configuration_editor.py -q`.
  Then hold back the server's messages in a browser and try by hand what the regression test leaves out: a caller's trait, a reload and **Test agent** in Agent Studio, text typed back to the server's value, a refused change, a lost connection, and the name in **New judge**, which must not ask. Add no test for these.
  Check: all tests pass with no existing test changed, each manual try matches the spec, and Project checks are green before merge.

## Dependencies and execution order

T001 must fail for the stated reason before T002 starts. T003 follows T002. No
task runs in parallel.
