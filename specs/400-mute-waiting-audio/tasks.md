# Tasks: Mute works while audio is still waiting to be sent

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. The gates need the failing test and the fix as two tasks. In
their first lines, `FR-004` is the restored requirement of issue 132.

## Phase 1: User Story 1 - Mute without losing the test (P1)

**Goal**: **Mute** mutes at once and the voice test goes on.

**Independent test**: The test table of T001.

- [X] T001 [US1] Reproduce `FR-004` with `code/management/tests/browser/test_test_lab.py::test_mute_lets_waiting_audio_leave`; expected failure: with audio waiting, the test ends as "Unavailable" at the press instead of muting; fix task T002
  Add the table with the four scenarios of the spec to `code/management/tests/browser/test_test_lab.py` (SC-001). The row with nothing waiting passes already.
- [ ] T002 [US1] Fix `FR-004` in `code/management/management_app/components/live_audio_js.py`; rerun `code/management/tests/browser/test_test_lab.py::test_mute_lets_waiting_audio_leave`
  Change `mute()`, `enqueue()`, `drain()`, `stop()` and the handling of a new generation as the plan describes (FR-001 to FR-005), and cover the edge cases of the spec in the same table.
  Remove `empty_socket` from `test_test_lab.py` and `press_mute_when_no_audio_is_queued` from `test_test_page.py`, so that the tests press **Mute** at any moment (SC-002). Update `docs/configuration-guide.md` and `docs/testing.md`.
  Check: the browser tests in `test_test_lab.py` and `test_test_page.py` and the unit tests in `test_test_console.py` pass. Then run `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and the same with `quick`; both pass.

## Dependencies and execution order

T002 follows T001. Project checks must be green before merge.
