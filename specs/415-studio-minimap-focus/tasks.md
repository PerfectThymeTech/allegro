# Tasks: Focused buttons and cards stay clear of the Studio minimap

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. The tests and the fix are already on the branch; the tasks
prove them and change no code.

## Phase 1: User Story 1 - Work on the canvas without hidden parts (P1)

**Goal**: The focus and all cards are visible, and only the confirmed handover goes.

**Independent test**: The two tests of T001.

- [ ] T001 [US1] Reproduce `FR-012` with `code/management/tests/browser/test_studio.py::test_the_focused_button_and_all_cards_stay_clear_of_the_toolbar_and_the_minimap`; expected failure: the Collapse button has the focus behind the minimap and the canvas does not move; fix task T002
  This test covers FR-001 and FR-002. FR-003 has `code/management/tests/unit/test_handover_rows.py::test_only_the_confirmed_row_goes_when_a_handover_and_a_connection_share_an_id` (SC-001).
  Check: with only the application files of the fix taken out, both tests fail; show the wrong fit and the wrong removal separately if a test stops before it reaches them.
- [ ] T002 [US1] Fix `FR-012` in `code/management/management_app/components/studio_view.py`, `code/management/management_app/components/studio.py` and `code/management/management_app/pages/studio_inspector/handovers.py`; rerun `code/management/tests/browser/test_studio.py::test_the_focused_button_and_all_cards_stay_clear_of_the_toolbar_and_the_minimap`
  The fix covers FR-001 to FR-003 as the plan describes, with the matching text in `docs/management-frontend.md`.
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_studio.py code/management/tests/unit/test_handover_rows.py` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` pass. The complete suite runs in CI.

## Dependencies and execution order

T001 must fail for the stated reason before T002 counts as done.
