# Tasks: Settings stay usable when the chosen voice is no longer offered

**Input**: [spec](spec.md), [plan](plan.md), [data model](data-model.md) and
[contract](contracts/missing-voice.md)

Run the commands from the repository root; `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. Apart from T001, every task
writes the named tests first and sees them fail for the named reason, changes the documents in the
same commit, and ends with `<ci> check`. Browser tests need `<ci> frontend` once. "Missing" means
that the voice list no longer has the voice. Record observed results in the ledger, not here.

## Phase 1: User Story 2 - Calls go on with the default voice (P1)

**Goal**: A missing published voice stops no conversation. It comes first, as asked in the answer
to Q1.

**Independent test**: With a missing published voice, a text conversation and a call start.

- [X] T001 [US2] Reproduce the refused conversations against FR-007 of `specs/606-voice-per-language/spec.md` with the failing test `code/backend/tests/integration/test_named_revision.py::test_a_missing_general_voice_stops_no_conversation`; expected failure: every start is refused because the runtime doesn't load the published version; fix task T002
  One test with three cases on the live version, each with the general voice `gone`: a text conversation; a call expected in German with an offered German voice, which must request that voice; and a call without one, which must request the default voice. `gone` must never be in what is sent to the voice model. Only this test is pushed, so that the failure can be seen.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_named_revision.py` fails in these three cases only. Record it with `gates.py log`.
- [X] T002 [US2] Fix the start of conversations so that FR-007 of `specs/606-voice-per-language/spec.md` holds again and the default voice replaces a missing general one (FR-007 to FR-009 of this feature) in `code/backend/src/caller_runtime/domain/configuration.py` and `domain/voices.py`; rerun `code/backend/tests/integration/test_named_revision.py::test_a_missing_general_voice_stops_no_conversation`
  Remove the check against the voice list and keep the form (data-model.md `conversationSettings.voice`). `call_voice` follows data-model.md, *Voice of a call*.
  Also write: rows with a missing general voice in the table of `code/backend/tests/unit/test_voices.py`; calls in `code/backend/tests/integration/test_live_composition.py`, among them one where a tester's pick wins and one where the record has the voice that spoke. In `code/backend/tests/unit/test_configuration_cache.py` a missing voice moves from the refused to the loaded settings, and a wrong form stays refused. That is the only existing case that changes.
  Documents: `docs/conversation-endpoints.md`, *Conversation settings*: the version loads, and the general voice counts while it is offered. In `docs/configuration-guide.md`, *Settings Page*, the runtime no longer refuses a version because of its voice.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_named_revision.py tests/integration/test_live_composition.py tests/unit/test_voices.py tests/unit/test_configuration_cache.py` passes. Record it with `gates.py log`.

## Phase 2: User Story 1 - Open the settings and choose another voice (P1)

**Goal**: The settings open, Channels names the missing voice, and an editor replaces it.

**Independent test**: With a missing published voice, open Channels, choose another voice and
publish.

- [X] T003 [US1] Accept the general voice that is already published (FR-001, FR-003, FR-004) in `code/management/management_app/services/configuration_validation.py`
  First write tests: with a known and an unknown list, the published missing voice is accepted and another missing one refused, in `code/management/tests/unit/test_configuration_validation.py`; and through the routes, the settings can be read, another change is published with the voice unchanged, an offered voice is published, and another missing one is refused, in `code/management/tests/contract/test_configuration_api.py`. Expected failure: 503 when reading.
  Documents: `docs/configuration-guide.md`, next to the voices of single languages (FR-011): what calls, Channels and publishing do with a missing general voice. In *Settings Page* there, the published voice is accepted when it is missing. The sentence about a new choice in `code/contracts/README.md` also covers the general voice.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_configuration_validation.py tests/contract/test_configuration_api.py` passes.
- [X] T004 [US1] Name the missing voice on Channels, and the default voice wherever Channels and Studio say what calls use (FR-002, FR-005, FR-006, FR-012) in `code/management/management_app/state/settings.py`, `pages/channels.py` and `components/studio_standard.py`
  The notice, its place and its text are in plan.md, *Page*. It also appears for a saved draft and in the read-only view, and never while the list is empty. The check of the form accepts the voice of the opened settings, so that other changes can be saved. The notices of the languages and of the expected language name the default voice when the general one is missing.
  First write tests: offered, missing, both voices missing, list unknown, a draft with the published voice, and saving another change, in `code/management/tests/unit/test_settings_state.py`; the bar in `code/management/tests/unit/test_studio_prompt_stack.py`; and in `code/management/tests/browser/test_channels_page.py` the notice above the cards, the choice by keyboard that removes it, 320 px, and the WCAG test in light and dark. Expected failure: no notice, and the missing voice is named as the one that calls use.
  Documents: the Channels section of `docs/management-frontend.md`.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_settings_state.py tests/unit/test_studio_prompt_stack.py tests/browser/test_channels_page.py` passes.
- [X] T005 [US1] Test a version with a missing general voice in Test Lab, and name the default voice there (FR-005) in `code/management/management_app/services/voice_choice.py`, `services/test_revisions.py` and `state/test_session.py`
  `fitting_voice` follows data-model.md, *Voice of a call*. While the list can't be read, the general voice counts as offered, like the voices of languages today. `tested_graph` also takes the general voice of the tested version; `VOICE_SETTINGS` stays as it is.
  First write tests: the named voice with a known and an unknown list in `code/management/tests/unit/test_test_session_state.py`; an earlier version with a missing voice can be tested but still not loaded as a draft, in `code/management/tests/unit/test_test_revision_state.py`; and in `code/e2e/tests/test_live_journey.py`, a voice test through both applications on a published version whose voice then leaves the list, which starts with the default voice. Expected failure: the missing voice is named, and the test on the earlier version is refused. The journey may pass at once, because T002 and T003 already make it work.
  Documents: the Test Lab section *Voice* of `docs/management-frontend.md`, and the sentence on earlier revisions in the Test Lab section of `docs/configuration-guide.md`.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_test_session_state.py tests/unit/test_test_revision_state.py` and `uv run --directory code/e2e --no-sync python -m pytest -q tests/test_live_journey.py` pass.

## Phase 3: User Story 3 - A saved draft always opens (P2)

**Goal**: A draft opens on any page after a restart, and with a voice that has left the list.

**Independent test**: Save a draft with a new voice for a language, forget the list, and open it.

- [X] T006 [US3] Accept what the stored draft already has when it is opened, saved or tested, so that Channels can name what is missing in it (FR-004, FR-010, FR-012) in `code/management/management_app/services/configuration_validation.py`, `services/drafts.py`, `services/test_revisions.py`, `state/test_revision.py` and `adapters/draft_repository.py`
  The argument `saved` and who passes it are in plan.md, *Console: what is accepted*. It covers data-model.md `conversationSettings.voice`, `conversationSettings.languageVoices` and `conversationSettings.expectedLanguage`.
  First write one table for the three values, each with an unknown list and with a list that lost it: the draft opens, another change is saved, a test is accepted, and request for review and publishing are refused until the known list has the value; and a value that is new in the change stays refused on saving. In `code/management/tests/integration/test_drafts.py`, `code/management/tests/unit/test_configuration_validation.py` and `code/management/tests/unit/test_test_revision_state.py`. In `code/management/tests/browser/test_channels_page.py`, a draft whose voice was never published and has left the list opens with the notice, publishing is refused, and it works after another choice. Expected failure: the draft can't be opened.
  Documents: one sentence on drafts in the same place of `docs/configuration-guide.md` as T003.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_drafts.py tests/unit/test_configuration_validation.py tests/unit/test_test_revision_state.py tests/browser/test_channels_page.py` passes.
- [X] T007 [US3] Give the voice list of every successful read of the status to the check (FR-010) in `code/management/management_app/composition.py`
  One wrapper around the read replaces every direct use of it, and `on_status` of the route goes away. The test application `code/management/tests/editor_app.py` uses the same wrapper. A failed read changes nothing.
  First write a test in `code/management/tests/integration/test_management_composition.py`: after a start, opening Test Lab alone is enough for the check to know the list, and a failed read keeps the last one. Expected failure: the list is unknown.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_management_composition.py tests/browser/test_channels_page.py` passes. No document describes who reads the list, so none changes.

## Dependencies

- T001, then T002. They need nothing else.
- T002 before T005, whose test through both applications needs the fixed runtime.
- T003 before T004, T005 and T006. T006 changes files of T003 and T005, so the order is T003 to T006.
- T007 needs only the existing code, and comes last because T006 makes the draft independent of it.
- No task is marked parallel: the tasks share files, and the management tests need the machine alone.

## Implementation strategy

Each task is one pushed commit. After T002 no update can stop conversations, and after T004 an
editor can repair the workflow. The full suite is the check `Project checks`.
