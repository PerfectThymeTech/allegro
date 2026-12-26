# Tasks: Focus returns to the card when the Studio inspector closes

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - Close the inspector and carry on (P1)

**Goal**: The card keeps the focus when new canvas data arrives.

**Independent test**: The regression test of T001.

- [ ] T001 [US1] Reproduce `FR-007` with `code/management/tests/browser/test_studio.py::test_the_card_keeps_the_focus_when_closing_brings_new_nodes`; expected failure: the card is hidden and does not have the focus after the inspector closes; fix task T002
  Add the test at the end of the file, for windows 1440 and 800 pixels wide (FR-001, FR-002; SC-001). Hold back React Flow's size measurements while the inspector closes, wait until the card shows that it is no longer selected, then expect it to be visible and focused. Use no delay or retry, and change no existing test.
  Check: `uv run --project code/management --locked python -m pytest code/management/tests/browser/test_studio.py -k brings_new_nodes -q` must fail in both cases for the stated reason, not in setup. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.
- [ ] T002 [US1] Fix `FR-007` in `code/management/management_app/components/configuration_graph.py`; rerun `code/management/tests/browser/test_studio.py::test_the_card_keeps_the_focus_when_closing_brings_new_nodes`
  In `useCallerGraphView`, copy `measured` from the current node with the same ID when new nodes replace the old ones (FR-001, FR-002). Leave the inspector unchanged and add no delay, retry or second focus call.
  Check: the T001 command passes in both cases. Then `uv run --project code/management --locked python -m pytest code/management/tests/browser/test_studio.py code/management/tests/browser/test_configuration_editor.py -q` passes with no existing test changed (SC-003). `uv run --locked mypy` in `code/management` and the `ci.py check` command of T001 pass.

## Phase 2: Verification

- [ ] T003 Run the keyboard test under load (SC-002): keep every processor busy with one endless loop per processor, and run `uv run --project code/management --locked python -m pytest code/management/tests/browser/test_studio.py -k keyboard_only -q` 20 times in a row.
  Check: all 20 runs report `4 passed`, and `git diff origin/main -- code/management/tests/browser/test_studio.py` shows only added lines at the end of the file. Project checks must be green before merge.

## Dependencies and execution order

T001 must fail for the stated reason before T002 starts. T003 follows T002. No
task runs in parallel.
