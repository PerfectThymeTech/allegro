# Tasks: Publish only the draft that the page shows

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - Publish what I see (P1)

**Goal**: Only the shown draft is checked and published.

**Independent test**: The regression tests of T001.

- [X] T001 [US1] Reproduce `FR-009` with `code/management/tests/contract/test_drafts.py::test_only_the_shown_draft_is_checked_and_published`; expected failure: the check can't name a draft yet, so without a name it answers for draft B, and with draft A's ID and version it answers 403 instead of 409; fix task T002
  The test discards A, creates B and expects 409 for the check with A's values, for the check of an older version of the same draft and for a publish with B's checked version but A's ID, 422 for only one of the two fields and for a publish without the ID, 403 for an unknown field or for the same fields on `GET /draft/v1`, 200 for B's check without both fields as the Overview sends it (FR-006), and nothing published. Page tests in `code/management/tests/unit/test_release_card_state.py`, named `test_…shown_draft…`: A discarded and B open, once at the check and once at **Publish** (how A ended, no publish, the note not sent, focus on the status), A changed (message, new check, note kept), a second refusal (check not available, no third request), and the shown ID and version in the check and the shown ID in the publish command (FR-001 to FR-004).
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/contract/test_drafts.py code/management/tests/unit/test_release_card_state.py -k shown_draft` fails for these reasons.
- [X] T002 [US1] Fix `FR-009` in `code/management/management_app/services/drafts.py`, `code/management/management_app/api/drafts.py` and `code/management/management_app/state/release_card.py`; rerun `code/management/tests/contract/test_drafts.py::test_only_the_shown_draft_is_checked_and_published`
  Implement steps 1 and 2 of the plan and describe the behavior in `docs/management-frontend.md`. Give the existing tests that publish the new field, without weakening what they expect. Keep the expectations of the update and review request tests unchanged for FR-004, and `state/overview.py` and its tests unedited for FR-006.
  Check: the T001 command passes, then `uv run --project code/management --locked python -m pytest -q code/management/tests -k "draft or release or overview or audit_privacy or test_copies or composition"`.

## Phase 2: User Story 2 - Fix the right item after a refused update (P2)

**Goal**: The sentence names the item that was refused.

**Independent test**: The regression tests of T003.

- [X] T003 [US2] Reproduce `FR-003` with `code/management/tests/contract/test_drafts.py::test_a_refused_update_names_the_refused_item`; expected failure: the errors of the refused update have no name; fix task T004
  In the test, live gets a new agent at the start of the list, and the update is refused because of another agent. Also cover a refused name, which must not appear. A page test with the same name in `code/management/tests/unit/test_release_card_state.py` expects the sentence to use the server's name, not the older graph's, and to be general without one (FR-005).
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/contract/test_drafts.py code/management/tests/unit/test_release_card_state.py -k refused_update_names` fails for these reasons.
- [ ] T004 [US2] Fix `FR-003` in `code/management/management_app/services/drafts.py` and `code/management/management_app/state/release_card.py`; rerun `code/management/tests/contract/test_drafts.py::test_a_refused_update_names_the_refused_item`
  Implement step 3 of the plan and add the names to the paragraph on **Problems** in `docs/management-frontend.md`.
  Check: the T003 command passes, then all of `code/management/tests/contract`, `code/management/tests/unit` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check`. The complete suite runs in CI.

## Dependencies and execution order

T001, T002, T003, T004. T003 follows T002 because both stories change the same files.
Each fix is pushed together with its reproducer.
