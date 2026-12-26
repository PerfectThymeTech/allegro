# Tasks: Console v2 command palette and keyboard help

Use [quickstart](quickstart.md) for full commands. Write tests first within each
task and commit each task separately. Record observations in ledger history or
the PR, never here. Merge `main` before T001 and before the last push (#351, #354
and #361 touch the same files).

## Phase 1: US1 — jump to a page (P1)

- [X] T001 [US1] Add the search button, the shortcut and the "Jump to" dialog with page results to every v2 page (FR-001, FR-002, FR-005, FR-006, FR-008). First write the US1 scenarios in the new `code/management/tests/browser/test_command_palette.py`: a tester sees only permitted pages; one keyboard journey in both themes covers open, filter, announcements, arrows, Enter, Esc, returned focus and contrast; the shortcut works in a text field and does nothing while another dialog, such as the session warning, is open; no match shows its message; typed text appears in no request, socket message or log (FR-004); below 768 px the icon keeps its name. Create `code/management/management_app/components/command_palette.py`, fill the search slot for v2 only in `code/management/management_app/components/frame.py`, and describe the dialog in `docs/management-frontend.md` and the new test file in `docs/testing.md`.
  Check: `pytest tests/browser/test_command_palette.py tests/browser/test_frame.py` (quickstart 2) passes with the legacy shell cases unchanged.

## Phase 2: US2 — jump to an agent or setting (P1)

- [X] T002 [US2] Open Agent Studio with the agent from the address, per the [contract](contracts/addresses.md) (FR-003). First write cases in the new `code/management/tests/unit/test_studio_address.py`: known agent, unknown agent with an earlier selection, empty parameter, unpublished edits kept, and a repeated load without the parameter that keeps a later selection. Add the v2 load handler to `code/management/management_app/state/configuration_editor.py`, bind it in `code/management/management_app/page_registry.py`, and update the Agent Studio section of `docs/management-frontend.md`. The legacy page keeps `enter_view`.
  Check: `pytest tests/unit/test_studio_address.py tests/unit/test_frame_components.py tests/browser/test_studio.py` (quickstart 1 and 2) passes.
- [X] T003 [US2] Open Channels at the section from the address, per the [contract](contracts/addresses.md), and share its names (FR-003). First extend `code/management/tests/unit/test_settings_state.py`: known, unknown and empty section, unpublished edits kept, and a name for every section and editable setting in `SECTION_FIELDS`. Add `SECTION_LABELS` and `SETTING_LABELS` ([data-model.md](data-model.md)) and the parameter to `code/management/management_app/state/settings.py`, use the maps in `code/management/management_app/pages/channels.py`, and update the Channels section of `docs/management-frontend.md`.
  Check: `pytest tests/unit/test_settings_state.py tests/browser/test_channels_page.py` (quickstart 1 and 2) passes with the page's wording unchanged.
- [X] T004 [US2] Load agents and settings for editors when the dialog opens (FR-002 to FR-004, FR-006, FR-009). First write the new `code/management/tests/unit/test_command_palette.py`: a session without the editor role, even with a version still open in the tab, gets no agent or setting from the server (SC-002); an editor gets agents (two with the same name both appear), sections and settings with their addresses; the agents come from an older version that the tab keeps, and from the version just read when none is open; a failure and a timeout name the source; a slow earlier load can't replace a later one; a second source, for a page that testers may open, needs no dialog change and gives a tester only its own results. Then extend `code/management/tests/browser/test_command_palette.py`: an editor types "bill" and opens Billing Desk by keyboard in both themes (SC-001), opens a setting's section, and with the read failing still opens pages and uses **Retry** (SC-003). Create `code/management/management_app/state/command_palette.py` with `CommandPaletteState.results`, `CommandPaletteState.status` and `CommandPaletteState.failed` ([data-model.md](data-model.md)), move the check in `enter_view` for keeping or reloading the open version into one method that both use in `code/management/management_app/state/configuration_editor.py`, connect the results in `code/management/management_app/components/command_palette.py`, and complete the description in `docs/management-frontend.md`.
  Check: `pytest tests/unit/test_command_palette.py tests/unit/test_configuration_draft.py tests/browser/test_command_palette.py` (quickstart 1 and 2) passes.

## Phase 3: US3 — learn the shortcuts (P2)

- [X] T005 [US3] Add the Help popover (FR-007, FR-008). First extend `code/management/tests/browser/test_command_palette.py`: open Help by keyboard, try every shortcut it lists on Overview and Agent Studio, with Esc for the settings in a narrower window and the search shortcut pressed while Help is open (SC-004), and close it with Esc back to its button, in both themes. Add Help to `code/management/management_app/components/command_palette.py`, fill the Help slot for v2 only in `code/management/management_app/components/frame.py`, and add Help to `docs/management-frontend.md`. Compare the top bar, dialog and Help with the images in #134.
  Check: `pytest tests/browser/test_command_palette.py tests/browser/test_frame.py` and `ci.py check` (quickstart 2 and 3) pass.

## Dependencies

T001 → T002 → T003 → T004 → T005. T004 links to the addresses from T002 and
T003. No parallel work: every task changes `docs/management-frontend.md`.

## Phase 4: Convergence

- [ ] T006 [US2] Offer **Retry** when the server doesn't answer because its connection is lost, per FR-006 and US2/AC4 (partial). Today the dialog then shows the pages without saying that agents and settings are missing, and a search for an agent stays on "Loading results". First extend `code/management/tests/browser/test_command_palette.py`: with the server connection lost, an editor opens the dialog and still opens a page from it; after the wait, the dialog says that agents and settings didn't load and offers **Retry**; once the connection is back, the agents appear and the message goes away. Then limit the wait in `code/management/management_app/components/command_palette.py` to a little longer than `READ_SECONDS` in `code/management/management_app/state/command_palette.py`, so that the server's own answer comes first, and describe it in `docs/management-frontend.md`. Expected: the new case fails before the change and passes after it, and `test_command_palette.py` and `ci.py check` pass. Record the results in the ledger history.
