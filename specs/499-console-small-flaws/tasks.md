# Tasks: Correct seven small flaws in Console v2

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. Merge `main` before T001.

## Phase 1: User Stories 1 and 2 - What is true now, and pages that look finished

**Goal**: All seven flaws are corrected.

**Independent test**: The tests of T001 and the browser checks of the
[quickstart](quickstart.md).

- [X] T001 [US1] Reproduce `FR-003` with `code/management/tests/browser/test_releases.py::test_selecting_a_revision_shows_what_it_changed`; expected failure: the details say "Published" with the time and zone but without the day; fix task T002
  This is FR-003 of spec 138 and FR-001 here. Extend that test to expect the day. In `code/management/tests/browser/test_notifications.py` add `test_opening_the_bell_shows_a_publish_from_the_last_minute` after the existing tests: open and close the bell, publish, open it again and expect the new row (FR-003 here); expected failure: the row is missing. In `code/management/tests/browser/test_test_lab.py` extend `test_lab_end_keeps_only_read_only_thread_until_departure` to expect a field that is off with "This session ended. Start a new session." (FR-004); expected failure: the field is only read-only. Add `test_lab_ended_field_hands_over_the_focus_and_comes_back`: the focus moves to **New session** if the session ends while it is in the field, and a new text session turns the field on again with its usual text and the focus; expected failure: the focus stays in the field.
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_releases.py code/management/tests/browser/test_notifications.py code/management/tests/browser/test_test_lab.py -k "selecting_a_revision or opening_the_bell or end_keeps_only or ended_field"` fails for these reasons.
- [ ] T002 [US1] [US2] Fix `FR-003` in `code/management/management_app/pages/releases.py` and implement steps 1 to 7 of the plan (FR-001 to FR-007); rerun `code/management/tests/browser/test_releases.py::test_selecting_a_revision_shows_what_it_changed`
  Also change, below `code/management/management_app/`: `components/notifications.py`, `components/lab_audio_js.py`, `components/lab_replay.py`, `components/brand.py`, `pages/conversations.py`, `pages/test_console.py`, `pages/agents.py` and `state/test_session.py`. Give the existing tests that quote the old sentences the new ones, without weakening them: `browser/test_conversations.py`, `browser/test_test_lab.py` and `unit/test_test_console.py` below `code/management/tests/`. Keep the tests of the timer's limit unedited. Update `docs/management-frontend.md` with its sequence diagram, and `docs/development-setup.md`.
  Check: the T001 command passes, then the commands of step 2 and the browser checks of step 3 of the [quickstart](quickstart.md). The complete suite runs in CI.

## Dependencies and execution order

T001, then T002. The fix is pushed together with its reproducer.
