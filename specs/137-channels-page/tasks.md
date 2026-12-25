# Tasks: Console v2 Channels page

Use [quickstart](quickstart.md) for full commands. Write tests first within each
task and commit each task separately. Record observations in ledger history or
the PR, never here.

## Phase 1: US1 — the voice channel (P1)

- [X] T001 [US1] Add the display values from [data-model.md](data-model.md) to `code/management/management_app/state/settings.py`: `SettingsState.voices`, `SettingsState.voice_language`, `SettingsState.section`, `SettingsState.changed` and `SettingsState.reset_id` (FR-002, FR-005, FR-006). First extend `code/management/tests/unit/test_settings_state.py` for missing accent or presentation, a stored voice outside the catalog, a value changed and changed back, unknown defaults and the first section with an error. Keep loading, validation and publishing as they are.
  Check: `pytest tests/unit/test_settings_state.py` (quickstart 1) passes, including the existing cases.
- [X] T002 [US1] Show the page with its Voice section in the v2 shell (FR-001 to FR-003, FR-005 to FR-008). First write the US1 scenarios in the new `code/management/tests/browser/test_channels_page.py`: cards and counts, filtering without changing the selection, change marks, confirmation, and choosing a voice and a timeout by keyboard and publishing them (SC-001). Create `code/management/management_app/pages/channels.py` with the header, notices, section menu, voice cards, remaining voice settings and explainer, and return it from `_channels` in `code/management/management_app/page_registry.py` for v2 only. Update the Channels heading in `code/management/tests/browser/test_frame.py`, and `docs/management-frontend.md` and `docs/testing.md`.
  Check: `pytest tests/browser/test_channels_page.py tests/browser/test_settings_page.py` (quickstart 2) passes with the legacy file unchanged.

## Phase 2: US2 — every other setting (P1)

- [X] T003 [US2] Add the Text, Handovers and Service sections to `code/management/management_app/pages/channels.py` (FR-004 to FR-007). First extend `code/management/tests/browser/test_channels_page.py`: one publication with changes from two sections, all ten settings published (SC-002), a refusal that opens the section with the error, a conflict that keeps the edits, and an unreachable service that is explained and read-only with unknown values. Update the Settings section of `docs/configuration-guide.md`.
  Check: `pytest tests/browser/test_channels_page.py` (quickstart 2) passes.

## Phase 3: Look and access

- [X] T004 Check every section in both themes (FR-008, SC-003). First extend `code/management/tests/browser/test_channels_page.py` for names, states, contrast of change marks and selected cards, and no sideways scrolling at 1180 px and 360 px, then fix what it finds in `code/management/management_app/pages/channels.py`. Compare the page with the images in #137 in a browser.
  Check: `pytest tests/browser/test_channels_page.py` and `ci.py check` (quickstart 2 and 3) pass.

## Dependencies

T001 → T002 → T003 → T004. No parallel work: the tasks share the page module
and its browser file.
