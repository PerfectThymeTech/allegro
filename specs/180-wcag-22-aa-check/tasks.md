# Tasks: Check all pages of Console v2 for WCAG 2.2 AA

**Input**: [spec](spec.md), [plan](plan.md) and [decisions](research.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. Paths without a folder are below `code/management/`.

## Phase 1: User Stories 1, 2 and 4 - All pages in one check

**Goal**: One check covers the focus and the size on all pages, and what it finds is fixed.

**Independent test**: `code/management/tests/browser/test_wcag.py` in both themes.

- [X] T001 [US1] [US2] [US4] Add `code/management/tests/browser/test_wcag.py`, correct what it finds, and name WCAG 2.2 AA (plan steps 1, 2, 5 and 9; FR-001, FR-002, FR-004, FR-005, FR-008 to FR-010)
  Write the check first, with the control finder shared from `tests/browser/test_preferences.py`; expected failure: at 320 px on Overview the session warning completely covers a focused link. Then share `allegroProtectFocus` of `management_app/components/control_toast.py` with `management_app/components/session_warning.py`. If the check finds more in the menus, correct it in the shared part, with size, distance or scroll margin only. Update `management_app/theme.py`, `tests/unit/test_theme.py`, `docs/testing.md` and, in `docs/management-frontend.md`, the table of graph conventions, the sentence about contrast and the session warning. FR-008 needs no code: `tests/browser/test_theme.py::test_the_button_switches_at_once_and_keeps_focus` proves it.
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_wcag.py code/management/tests/browser/test_preferences.py code/management/tests/browser/test_frame.py code/management/tests/unit/test_theme.py` and `uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_controls.py -k "toast or confirmation"` pass, `git grep -n "WCAG 2.1" -- code docs` finds nothing, and the first two flaws of the [quickstart](quickstart.md) make the check fail.

## Phase 2: User Story 3 - The first moment and the main button

**Goal**: The checks fail when the first background or the main button is wrong.

**Independent test**: The two extended tests in `code/management/tests/browser/test_theme.py`.

- [X] T002 [US3] Extend the checks of the first background and the main button in `code/management/tests/browser/test_theme.py` (plan steps 3 and 4; FR-006, FR-007)
  Extend `test_the_first_paint_is_already_in_the_stored_theme` to 12 cases: Login, No access and Role required, both system themes, no stored choice and the opposite one. In `test_primary_actions_use_the_button_gradient_with_white_text` measure the real **Stay signed in** button of a short session. The behavior exists, so both pass at once and need the proof below.
  Check: `uv run --project code/management --locked python -m pytest -q -m browser code/management/tests/browser/test_theme.py -k "first_paint or primary_actions"` passes, and fails with the third and fourth flaw of the [quickstart](quickstart.md).

## Phase 3: User Story 2 - Agent Studio without dragging

**Goal**: A person can move a card and see every part of the canvas without dragging.

**Independent test**: The new tests in `code/management/tests/browser/test_studio.py`.

- [ ] T003 [US2] Add the **Move** buttons, bring a choice in the outline into view, and keep moved places, in `code/management/management_app/` (plan steps 6 to 9; FR-003)
  Write three tests in `tests/browser/test_studio.py` first. `test_a_card_moves_without_dragging`: each button moves the card by 24 px and keeps the focus, the text is announced on every press, an agent stops at the edge of its community, also of a collapsed one, and the place stays after another selection and a new load; expected failure: no such buttons. `test_a_dragged_card_keeps_its_place_after_a_selection`; expected failure: the card jumps back. `test_the_outline_brings_an_item_into_view_without_dragging`: at 200 percent, the same item twice, and an agent of a collapsed community; expected failure: the canvas doesn't move. Then change `components/studio.py`, `components/studio_view.py`, `components/configuration_graph.py`, `pages/studio_inspector/__init__.py` and `pages/community_agent.py`. Describe both ways in `docs/management-frontend.md`.
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_studio.py code/management/tests/browser/test_studio_inspector.py code/management/tests/browser/test_configuration_editor.py code/management/tests/browser/test_wcag.py` passes, the `test_a_dragged_card` test fails with the fifth flaw of the [quickstart](quickstart.md), then its steps 3 and 4. The complete suite runs in CI.

## Dependencies and execution order

T001, T002, T003. T001 comes first because its check also covers the new buttons of T003. T002
is independent.
