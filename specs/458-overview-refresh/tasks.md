# Tasks: The Overview refreshes on time while the page keeps rendering

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. The gates need the failing test and the fix as two tasks.

## Phase 1: User Story 1 - The cards stay current (P1)

**Goal**: Repeating checks run on time, however often the page renders.

**Independent test**: The regression test of T001.

- [ ] T001 [US1] Reproduce `FR-009` with `code/management/tests/browser/test_display.py::test_checks_run_on_time_while_the_page_keeps_rendering`; expected failure: no check has run after 60 seconds, because each render started the timer again; fix task T002
  Add the two checks to `code/management/tests/gallery.py` and the test to `code/management/tests/browser/test_display.py`, and name it in `docs/testing.md` (SC-001).
- [ ] T002 [US1] Fix `FR-009` in `code/management/management_app/components/configuration_graph.py`; rerun `code/management/tests/browser/test_display.py::test_checks_run_on_time_while_the_page_keeps_rendering`
  Change `CallerInterval` as the plan describes (FR-001 to FR-003).
  Check: run `test_cards_refresh_failure_and_retry_by_keyboard` and `test_keyboard_journey_over_ranges_refresh_failure_and_retry` 20 times each under CPU load, before and after, unchanged (SC-002). Run the browser tests of Studio, Settings, Channels, Test Lab, Simulated callers and the notifications. Correct a test only if it passed because the timer never ran, and name it in the pull request. Then run `ci.py check` and `ci.py quick`.

## Dependencies and execution order

T002 follows T001. Project checks must be green before merge.
