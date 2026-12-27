# Tasks: Let a judge that uses a model block a release

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Write each test first and see it
fail. Record observed results in the ledger, not here.

## Phase 1: User Story 1 - Let a judge that uses a model block a release (P2)

**Goal**: An editor decides it directly, and the missing comparison stays visible.

**Independent test**: The browser test of T002.

- [ ] T001 [US1] Accept the gate for a judge that uses a model in `code/management/management_app/services/evaluation.py` (FR-001, FR-004), and remove the unused refusal text mapping in `code/management/management_app/state/judges.py`.
  Tests: in `code/management/tests/integration/test_evaluation.py`, the test for the old refusal becomes one that an editor stores such a judge with the gate and a threshold, and one that a tester is refused and nothing is written. Remove the old refusal case in `code/management/tests/unit/test_judges_state.py`.
  Docs: `docs/architecture.md`.
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/integration/test_evaluation.py code/management/tests/unit/test_judges_state.py` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` pass.
- [ ] T002 [US1] Enable the switch, ask before it goes on, and show the note in `code/management/management_app/state/judges.py` and `code/management/management_app/pages/judges.py` (FR-002 to FR-005).
  Test: one keyboard journey in `code/management/tests/browser/test_judges.py`, in the light theme and in the dark theme at 320 px: cancel, confirm, change the threshold, save, reload, see the note on the page and in the list, switch off without a question. A tester sees the note and no switch. It includes the accessibility check of the open dialog. Correct the existing test that expects a disabled switch.
  Docs: `docs/management-frontend.md` and `docs/testing.md`.
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_judges.py code/management/tests/unit/test_judges_state.py` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` pass. The complete suite runs in CI.

## Dependencies and execution order

T001, then T002: the page can only save the gate once the server accepts it.
