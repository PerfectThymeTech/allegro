# Tasks: A fitting voice for each language

**Input**: [spec](spec.md), [plan](plan.md), [data model](data-model.md) and
[contract](contracts/voice-per-language.md)

Run the commands from the repository root; `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. Every task writes the
named tests first and sees them fail for the named reason, changes the documents in the same
commit, and ends with `<ci> check`. Browser tests need `<ci> frontend` once. Record observed
results in the ledger, not here.

## Phase 1: User Story 2 - The call starts with the fitting voice (P1)

**Goal**: The runtime finds the language and the voice of a call. It comes first, because it is
deployed first and all other stories need it.

**Independent test**: With a German voice, a call expected in German requests it and one in English
doesn't.

- [X] T001 [US2] Load both settings and choose the voice of the language (FR-006, FR-007, FR-008, FR-010, FR-014) in `code/backend/src/caller_runtime/domain/configuration.py`, `domain/visibility.py`, `domain/voices.py` and `composition.py`
  Fields: data-model.md `ConversationSettings.expectedLanguage` and `ConversationSettings.languageVoices`. Accept them with the next free schema version. The rule is one function in `domain/voices.py`; without a language in the permit the setting counts, otherwise English.
  First write a table in `code/backend/tests/unit/test_voices.py`: no choice, German with a German voice, English with a German voice, a picked voice, a voice that left the catalog, a language that left the catalog. Add a call with each result to `code/backend/tests/integration/test_live_composition.py`, one that switches the language and keeps the voice, and the form and the schema version to `code/backend/tests/unit/test_configuration_cache.py`. Expected failure: the settings are refused as unknown.
  Documents: the rule and the fallback in `docs/conversation-endpoints.md`, *Conversation settings*; the order of the update and the way back in `docs/runbooks/configuration.md`, in a section like *Schema 2.3.0 Rollback Order* (FR-017).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_voices.py tests/unit/test_configuration_cache.py tests/integration/test_live_composition.py` passes, with the existing cases unchanged.
- [X] T002 [US2] Greet in the language of the call (FR-009, FR-010) in `code/backend/src/caller_runtime/composition.py`, `domain/configuration.py`, `services/modality_defaults.py`, `services/greeting.py`, `services/conversation.py` and `services/conversation_agents.py`
  Replace only "Start in English.", only in texts that a release shipped, only for voice and only for another language. Add the hashes of the four shipped versions of the voice rules, from the Git history. The language of the call reaches the conversation before `controller.prepare()`. The size check counts the English sentence.
  First write tests for German and English: every shipped version of both texts, also together with the words for the model from #594, and an own text in `code/backend/tests/contract/test_modality_defaults.py`; the greeting request in `code/backend/tests/unit/test_greeting.py`; the text of the agents, text mode and the size limit in `code/backend/tests/unit/test_agent_composition.py`; and the instructions that a German call sends in `code/backend/tests/integration/test_live_composition.py`. Expected failure: the German cases still say English.
  Documents: what the shipped texts do with the language, and what an editor of own texts must change, in `docs/configuration-guide.md`, *Voice and text behavior*.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_modality_defaults.py tests/unit/test_greeting.py tests/unit/test_agent_composition.py tests/integration/test_live_composition.py` passes.
- [X] T003 [US2] Let the start of a voice call name a language (FR-006) in `code/backend/src/caller_runtime/domain/conversation.py` and `composition.py`, `code/management/management_app/models/test_session.py` and `code/contracts/permit_vector.py`
  Field: data-model.md `StartPermit.language`, in both applications.
  First extend `code/backend/tests/contract/test_permit_vector.py` and `code/management/tests/contract/test_permit_vector.py` with one shared permit that names German, a wrong form and a text permit with a language, and `code/backend/tests/integration/test_live_composition.py` with a permit that wins over the setting in both directions. Expected failure: the permit refuses the unknown field.
  Documents: the claim in `docs/conversation-endpoints.md`, *Shared connection contract*.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_permit_vector.py tests/integration/test_live_composition.py` and `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_permit_vector.py` pass.

## Phase 2: User Story 1 - Choose a voice for a language (P1)

**Goal**: An editor chooses the voices and the expected language on Channels.

**Independent test**: Choose a German voice, publish, reload the page and compare the settings.

- [X] T004 [US1] Validate, publish and compare both settings (FR-001, FR-002, FR-004, FR-010, FR-015, FR-016) in `code/management/management_app/models/configuration.py`, `services/configuration_validation.py`, `services/configuration_publication.py`, `services/revision_changes.py`, `services/issue_wording.py` and `api/configuration.py`, and in `code/contracts/configuration.schema.json`
  Fields: data-model.md `ConversationSettings.expectedLanguage` and `ConversationSettings.languageVoices`, with the table for publishing there. Write the next free schema version only with one of them. Leave both out for people who only test. Generate the published schema from the model again.
  First write one case per row of that table in `code/management/tests/unit/test_configuration_validation.py`, the names of both settings in `test_revision_changes.py` and `test_issue_wording.py` next to it, the schema version with and without them in `code/management/tests/integration/test_configuration_persistence.py`, and the answer for a tester in `code/management/tests/contract/test_configuration_api.py`. Expected failure: the settings are refused as unknown.
  Documents: the fields, their schema version and who receives them in `code/contracts/README.md` and `docs/configuration-guide.md`, and the version in the diagram of `docs/architecture.md`.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_configuration_validation.py tests/unit/test_revision_changes.py tests/unit/test_issue_wording.py tests/integration/test_configuration_persistence.py tests/contract/test_configuration_api.py` passes.
- [X] T005 [US1] Show "Expected language" and "Voices for single languages" on Channels (FR-001 to FR-006) in `code/management/management_app/pages/channels.py`, `state/settings.py` and the new `services/voice_choice.py`
  Build the page as in the plan, *Page*, with the existing components. `services/voice_choice.py` has the rule that Test Lab also uses. Without a recorded sample the voice stays selectable and the row says "Sample unavailable".
  First write the draft, the marks for changes, saving, removing a choice and restoring in `code/management/tests/unit/test_settings_state.py`, and in `code/management/tests/browser/test_channels_page.py` choosing, playing and publishing a German voice with the keyboard, the voices offered per language, a voice without a sample, 320 px, and a catalog that can't be read: the page keeps and names the choices, and publishing loses none. Expected failure: the list isn't on the page.
  Documents: the choice in `docs/configuration-guide.md`, *Voice and text behavior*, and the page in `docs/management-frontend.md`, *Channels Page*.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_settings_state.py tests/browser/test_channels_page.py tests/browser/test_wcag.py` passes.

## Phase 3: User Story 3 - The same rule in tests, visible afterwards (P2)

**Goal**: Test Lab and simulated callers follow the rule, and a conversation shows its voice.

**Independent test**: Run one test per way with a German voice, and read the voice in each
conversation.

- [X] T006 [US3] Choose the expected language of a voice test in Test Lab (FR-011) in `code/management/management_app/models/test_session.py`, `api/test_sessions.py`, `state/test_session.py`, `components/lab_voice.py` and `components/live_audio_js.py`
  Field: data-model.md `StartPermit.language`. The answers for a wrong language, an unreadable catalog and a repeated request are in the contract. The chip "Published voice" names the voice that the rule gives; people who only test still see "Published voice", because they don't receive the settings.
  First write these answers in `code/management/tests/contract/test_browser_tests.py`, next to those for a picked voice, and the voice of the chip for each language, an own pick, a draft and an earlier version in `code/management/tests/unit/test_test_session_state.py`, and one test started in German in `code/management/tests/browser/test_test_lab.py`. Expected failure: the request refuses the unknown field.
  Documents: `docs/management-frontend.md`, *Test Lab page*, and `docs/configuration-guide.md`, *Test Lab conversation*.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_browser_tests.py tests/unit/test_test_session_state.py tests/browser/test_test_lab.py tests/browser/test_wcag.py` passes.
- [X] T007 [US3] Give simulated callers an optional language (FR-012) in `code/management/management_app/models/evaluation.py`, `services/evaluation_talk.py`, `services/caller_conversation.py`, `services/caller_calls.py`, `services/caller_tries.py`, `services/evaluation_runs.py`, `state/callers.py` and `components/caller_editor.py`
  Field: data-model.md `Persona.language`. Both permits of a spoken call name it, a permit for text never does. A caller without it stays byte for byte the same.
  First write both cases of the field in `code/management/tests/unit/test_evaluation_models.py`, the form in `code/management/tests/unit/test_callers_state.py`, the permits of a spoken and a written conversation in `code/management/tests/integration/test_voice_calls.py` and `test_caller_tries.py` next to it, and choosing a language in `code/management/tests/browser/test_callers.py`. In `code/backend/tests/unit/test_caller_voice.py`, show that the caller's own voice differs from the German voice that answers. Expected failure: the caller refuses the unknown field.
  Documents: `docs/management-frontend.md`, *Simulated callers*.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_evaluation_models.py tests/unit/test_callers_state.py tests/integration/test_voice_calls.py tests/integration/test_caller_tries.py tests/browser/test_callers.py` and `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_caller_voice.py` pass.
- [X] T008 [US3] Store the voice that spoke and show it in the conversation (FR-013) in `code/backend/src/caller_runtime/domain/records.py`, `services/conversation_policy.py`, `services/record_writer.py`, `services/record_queries.py`, `composition.py` and `api/records.py`, in `code/contracts/conversation-records.openapi.json`, and in `code/management/management_app/adapters/record_client.py` and `state/conversation_timeline.py`, `state/conversations.py` and `composition.py`
  Field: data-model.md `Record.voice`. The runtime sends it only with `Prefer: call-voice`; the console asks for it together with the latency. The published contract is a copy of [version 1.3.0](contracts/conversation-records.openapi.json). The name of the voice comes from the catalog, read when a conversation with a voice is opened; if it can't be read, the id is shown.
  First write a voice, a text and an older record in `code/backend/tests/unit/test_record_model.py`, the voice after the rule, after a pick, after a fallback and in a simulated call in `code/backend/tests/integration/test_voice_records.py`, the answer with and without the preference in `code/backend/tests/contract/test_record_reads.py`, the new source, version and field in `test_record_schema.py` next to it, the reading in `code/management/tests/contract/test_record_client.py`, the first entry with a known, an unknown and no voice in `code/management/tests/unit/test_conversation_timeline.py`, an unreadable catalog in `test_conversations_state.py` next to it, and one conversation in `code/management/tests/browser/test_conversations.py`. Expected failure: the record has no voice.
  Documents: `docs/conversation-endpoints.md`, *Record fields and compatibility*, `code/contracts/README.md`, *Conversation records*, and `docs/runbooks/conversation-records.md`, *Roll back or restore*.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_record_model.py tests/integration/test_voice_records.py tests/contract/test_record_reads.py tests/contract/test_record_schema.py` and `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_record_client.py tests/unit/test_conversation_timeline.py tests/unit/test_conversations_state.py tests/browser/test_conversations.py` pass.

## Phase 4: User Story 4 - A chosen voice is no longer offered (P2)

**Goal**: Channels says which voice is missing. The fallback itself is part of T001, and that
publishing still works is part of T004.

**Independent test**: Publish a German voice, take it out of the catalog, start a call expected in
German and open Channels.

- [X] T009 [US4] Name a missing voice on Channels (FR-005, FR-015) in `code/management/management_app/pages/channels.py` and `state/settings.py`
  The notice stands in the row of the language, also if the catalog no longer has the language. It names the voice, the language and the voice that is used instead, and goes away with another choice. An expected language that the catalog no longer has gets the same notice at "Expected language": calls still greet in it.
  First write all three cases in `code/management/tests/unit/test_settings_state.py`, and in `code/management/tests/browser/test_channels_page.py` the notice, an unrelated change that still publishes, and removing the voice. Expected failure: no notice is shown.
  Documents: `docs/configuration-guide.md`, *Voice and text behavior*, next to the choice.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_settings_state.py tests/browser/test_channels_page.py tests/browser/test_wcag.py` passes.

## Phase 5: Fit with the neighbor

- [X] T010 Check the fit with #613 (FR-009) in `code/backend/tests/unit/test_greeting.py`
  If #613 is on main by then, merge main, keep both changes in the shared lines, take the next free schema version, and first write a test that a German call asks for a German greeting with the German words that say it is an AI. If #613 isn't on main, change nothing and log that #613 adds this test and takes the next version.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_greeting.py tests/contract/test_modality_defaults.py tests/unit/test_agent_composition.py` passes.

## Dependencies and execution order

T001 to T010 in this order; several of them change the same files. T001 to T003 are the runtime,
and T004 and T005 complete the smallest useful version. T006, T007 and T008 don't need each other.
T009 needs T005. Project checks must be green before the merge.

After the merge and the deployment to `int`, and before the release, a maintainer makes the calls
in [quickstart.md](quickstart.md) (FR-018).

## Phase 6: Convergence

- [X] T011 Publish a German voice through management and start one voice test in German and one in English through both applications in `code/e2e/tests/test_live_journey.py` per SC-002 (partial)
  Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py e2e` passes. Expected outcome: the German test asks the voice model for the German voice, and the English one for the voice that is used otherwise. The test fails if the runtime ignores the language that management names.
