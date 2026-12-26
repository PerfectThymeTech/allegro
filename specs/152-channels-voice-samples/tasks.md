# Tasks: Console v2 Channels voice samples

Use [quickstart](quickstart.md) for full commands. Write tests first within each
task and commit each task separately. Merge `main` before the first code change
and again before the last push. Record observations in ledger history or the PR,
never here.

## Phase 1: US1 and US2 — hear and compare voices (P1)

- [X] T001 [US1] Serve the clips to editors in the new `code/management/management_app/api/voice_samples.py`: the clip list (data-model.md `Clip.file`, `Clip.list`) and the route of [the contract](contracts/voice-samples.md) (FR-005, FR-009). First write `code/management/tests/contract/test_voice_samples_api.py`: refused without a session and without the editor role, an unknown voice and a path-like name answered 404, a missing folder, and a served clip. Mount the route next to the releases route in `code/management/management_app/composition.py`, for v2 only, and extend the list of v2 routes in `code/management/tests/integration/test_management_composition.py`, which also proves that the route is absent with v2 off. Describe the route in `docs/management-frontend.md` (FR-010).
  Check: `pytest tests/contract/test_voice_samples_api.py tests/integration/test_management_composition.py` (quickstart 1) passes.
- [X] T002 [US1] [US2] Add the button to the cards (FR-001 to FR-004, FR-006, FR-009). First extend `code/management/tests/unit/test_settings_state.py` for data-model.md `SettingsState.voices[].sample`, and `code/management/tests/browser/test_channels_page.py` with synthetic clips from `code/management/tests/editor_app.py`: one keyboard journey in both themes that plays a voice, starts a second one, starts two quickly one after the other, stops by Stop, filter, section change and leaving, keeps the chosen voice, and meets the contrast rules for the button and the text (SC-001, SC-002); a clip that fails and is tried again; and no clips at all while a voice is still chosen and published (SC-003). Then add `code/management/management_app/components/voice_sample.py` with the [button states](data-model.md#button-states-in-the-browser), set the value in `code/management/management_app/state/settings.py`, and rebuild the card in `code/management/management_app/pages/channels.py` with the button beside the label. Update the card's locator in the existing contrast test. Describe the button in `docs/management-frontend.md` and `docs/configuration-guide.md`, and the tests in `docs/testing.md` (FR-010).
  Check: `pytest tests/unit/test_settings_state.py` and `pytest tests/browser/test_channels_page.py tests/browser/test_settings_page.py` (quickstart 1 and 2) pass.

## Phase 2: US3 — create the samples (P2)

- [ ] T003 [US3] Add `code/tools/scripts/create_voice_samples.py` (FR-007, FR-008). First write `code/backend/tests/unit/test_create_voice_samples.py` with a stand-in for the voice connection: one clip per catalog voice with the sentence of its language (data-model.md `Script.sentences`, `Clip.file`), only the sentence and the fixed instruction are sent, a failed, silent or too long clip is named, ends the run with an error and leaves the earlier file untouched (SC-005), a later run replaces the clips, and chosen voices can be created alone. Send the Azure token only to an approved Azure address. Document running it, listening to every clip and adding the clips in `docs/configuration-guide.md` (FR-010).
  Check: `pytest tests/unit/test_create_voice_samples.py` (quickstart 3) passes without a network call.

## Phase 3: Final check

- [ ] T004 Compare the cards with the image in #152 in a browser in both themes and at 360 px, and fix what differs in `code/management/management_app/pages/channels.py` (FR-006). Merge `main` and run every check again.
  Check: `ci.py check` (quickstart 4) and the tests of quickstart 1 to 3 pass.

## Dependencies

T001 → T002 → T003 → T004. T003 needs nothing from T002, but both edit
`docs/configuration-guide.md`, so it follows it. T001 and T002 already
give editors the page; T003 gives maintainers the clips.
