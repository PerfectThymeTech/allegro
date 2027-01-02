# Tasks: Pronunciation list and speaking style of the brand

**Input**: [spec](spec.md), [plan](plan.md), [research](research.md), [data model](data-model.md),
[contract](contracts/configuration.md), [quickstart](quickstart.md)

Run the commands from the repository root. In each task, write the tests first and see them fail for the
named reason. `<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`,
`<backend>` is `uv run --directory code/backend --no-sync python -m pytest -q`, and `<management>` is
`uv run --directory code/management --no-sync python -m pytest -q`. After each task, `<ci> check` passes, and
after each change of a document also
`uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`. Record observed results in the
ledger, not here.

**Before T001**: pull request #725 (version 2.7.0 of the contract, #723) is in `main`, and `main` is merged into
this branch. If it isn't in `main` yet, stop and say so. If 2.7.0 went to another change, take the next free
number only after asking.

**Size**: the plan counts 410 new lines of product code. Count them again in T006. Above 430, stop and ask.

**Already done**: the [research](research.md) says whether Azure offers a voice of its own for a brand (FR-019).

**After the merge, not a task**: the recordings in `int` (FR-018, SC-001), as the quickstart describes.

## Phase 1: Foundational - the contract, the call and the rules

**Goal**: Both settings can be stored, checked and used in a call. The page doesn't show them yet.

- [X] T001 Let the runtime accept version 2.8.0 in `code/backend/src/caller_runtime/domain/configuration.py` and `code/backend/src/caller_runtime/domain/visibility.py` (FR-013, FR-015)
  Follow `contracts/configuration.md` and the rules of `data-model.md` for `pronunciations`, `pronunciations[].word`, `pronunciations[].sayAs`, `pronunciations[].language` and `speakingStyle`. Someone who only tests can use such a version, and receives neither field. Tests go to `code/backend/tests/unit/test_configuration_cache.py` and `code/backend/tests/unit/test_community_visibility.py`: a version with both loads, a language that the catalog doesn't have loads too, each wrong length, form and count is refused, and a version without them keeps its schema version. In the same commit, describe 2.8.0 in `code/contracts/README.md` and `docs/conversation-endpoints.md`.
  Check: `<backend> tests/unit/test_configuration_cache.py tests/unit/test_community_visibility.py` passes; before the change, 2.8.0 is refused.
- [X] T002 Add both settings to the instructions of the voice in the new `code/backend/src/caller_runtime/services/brand_voice.py` and in `code/backend/src/caller_runtime/composition.py` (FR-002, FR-003, FR-006, FR-007, FR-008, FR-009, FR-010, FR-012, SC-002, SC-003)
  Use the order and the text of `contracts/configuration.md`. Tests go to the new `code/backend/tests/unit/test_brand_voice.py`, `code/backend/tests/integration/test_live_composition.py` and `code/backend/tests/integration/test_named_revision.py`. They show: without both settings the instructions are the same byte by byte; each setting alone and both together stand in their place; a German call gets the German entries and those without a language, and the German one wins for the same word, also with other capital letters; a handover keeps the instructions; the prompts of the agents, a text conversation and the voice of a simulated caller stay the same; a test of a draft or of an earlier version uses the settings of that version, and a running call keeps its settings when a new version is published. With 50 full entries, a full style, the shipped voice text and a full list of the agents, the instructions stay within 16 KiB, and the list of the agents is as long as without the settings. The fixed rules with the longest introduction stay within 1,400 bytes, and the sentences within 700. In the same commit, describe the order in `docs/conversation-endpoints.md` and the new settings in the diagram of `docs/architecture.md`.
  Check: `<backend> tests/unit/test_brand_voice.py tests/unit/test_agent_composition.py tests/integration/test_live_composition.py tests/integration/test_named_revision.py` passes; before the change, the instructions contain neither setting.
- [X] T003 Store and check both settings in the new `code/management/management_app/services/brand_voice.py` and in `code/management/management_app/models/configuration.py`, `code/management/management_app/services/configuration_validation.py`, `code/management/management_app/services/issue_wording.py`, `code/management/management_app/services/configuration_publication.py` and `code/management/management_app/api/configuration.py` (FR-001, FR-002, FR-004, FR-011, FR-012, FR-013, FR-015)
  Follow all rules, the room and the table *Refusals* of `data-model.md` for `pronunciations`, `pronunciations[].word`, `pronunciations[].sayAs`, `pronunciations[].language` and `speakingStyle`. Write 2.8.0 only if one of them is used. In the same commit, generate `code/contracts/configuration.schema.json` from the models. Tests go to the new `code/management/tests/unit/test_brand_voice.py`, `code/management/tests/unit/test_configuration_validation.py`, `code/management/tests/unit/test_issue_wording.py`, `code/management/tests/contract/test_runtime_configuration.py` and `code/management/tests/contract/test_configuration_api.py`: each row of *Refusals* as one table of cases, 50 and 51 entries, 40 and 41, 60 and 61, 300 and 301 characters, Japanese entries, a long voice text that makes a saved list too long, a voice text at its own limit without both settings that can still be saved, a marked secret that appears in no sentence and no log, an old version that keeps its number and hash, and no field for people who only test.
  Check: `<management> tests/unit/test_brand_voice.py tests/unit/test_configuration_validation.py tests/unit/test_issue_wording.py tests/contract/test_runtime_configuration.py tests/contract/test_configuration_api.py` passes; before the change, both fields are unknown.

## Phase 2: User Story 1 - Names are said right (P1)

**Goal**: An editor keeps the list on Channels.

**Independent test**: Add two names, publish, and read them in the published version.

- [X] T004 [US1] Add the card **Pronunciation** in `code/management/management_app/pages/channels.py` and `code/management/management_app/state/settings.py` (FR-001, FR-002, FR-011, FR-013, FR-016, SC-004)
  Follow *The page* in the plan. The older Settings page keeps both settings when it saves. Tests go to `code/management/tests/unit/test_settings_state.py` and `code/management/tests/browser/test_channels_page.py`: add, change and remove by keyboard only, with the focus in the new row and back on **Add a word**; an empty row is ignored; a half row is refused with its number, and nothing typed is lost; "50 of 50 words" and a disabled **Add a word**; a smaller number with a long voice text; a language that left the catalog stays in its row; read-only; names of fields and buttons; axe in both themes; 320 px and 1280 px without a hidden control. In the same commit, describe the card in `docs/configuration-guide.md` and `docs/management-frontend.md`.
  Check: `<ci> frontend` once, then `<management> tests/unit/test_settings_state.py` and `<management> tests/browser/test_channels_page.py` pass; before the change, the card is missing.

## Phase 3: User Story 2 - The voice sounds like the brand (P1)

**Goal**: An editor describes the style on Channels.

**Independent test**: Choose an example, change it, publish, and read it in the published version.

- [X] T005 [US2] Add the card **Speaking style** and its line in *How a voice turn is built* in `code/management/management_app/pages/channels.py` and `code/management/management_app/state/settings.py` (FR-004, FR-005, FR-006, FR-013, FR-016)
  Follow *The page* in the plan. Tests go to the same two files as in T004: write a style, choose each of the three examples and change it, the number of characters, 301 characters and a secret refused with one sentence under the field, read-only, and the new order in *How a voice turn is built*. In the same commit, describe the card in `docs/configuration-guide.md` and `docs/management-frontend.md`.
  Check: `<management> tests/unit/test_settings_state.py` and `<management> tests/browser/test_channels_page.py` pass; before the change, the card is missing.

## Phase 4: User Story 4 - Part of every version (P2)

**Goal**: Both settings go through draft, list of changes, publishing, going back and export.

**Independent test**: Publish both, change them in a draft, compare, publish, and go back.

- [X] T006 [US4] Show each entry in the list of changes in `code/management/management_app/services/revision_changes.py`, and prove the way of both settings through every version (FR-014, FR-015, FR-017)
  Tests go to `code/management/tests/unit/test_revision_changes.py` and `code/management/tests/integration/test_configuration_persistence.py`: an added, a changed and a removed entry, with and without a language, the old and the new style, and going back to a version with and without both. If `code/management/management_app/services/version_file.py` of #720 is in `main`, also test there that export and import keep both. If it isn't, say so in the pull request, so that #720 adds the test. In the same commit, describe in `docs/runbooks/configuration.md` that the runtime is deployed first and what to publish before going back to an older runtime. Count the new lines again with `git diff --numstat` against `main`, and record the number in the ledger.
  Check: `<management> tests/unit/test_revision_changes.py tests/integration/test_configuration_persistence.py` passes; before the change, the list shows technical text.

## Dependencies

T001, then T002 and T003, then T004, T005 and T006 in this order. T002 and T003 touch different files, but one session does them one after the other.

User Story 3 has no phase of its own: its rules are in T003, and the page shows them in T004 and T005.

**First useful step**: T001 to T004. An editor can then keep the list, and every call uses it.

## Phase 5: Convergence

- [X] T007 Prove in `code/e2e/tests/test_live_journey.py` that a list and a style published in the management application reach the voice of a call in the runtime per FR-003 (partial)
  Both real applications take part: publish a version with a style and entries for German, for English and without a language, then start a voice test in German and one in English. Each session instruction contains the style and exactly the names of its language and those without one, and the published version has the schema version 2.8.0. No product code changes. Record the results in the ledger.
  Check: `uv run --directory code/e2e --locked --reinstall-package caller-runtime --reinstall-package caller-management python -m pytest -q tests/test_live_journey.py -k brand` passes; it fails when the runtime leaves the block of the brand out. The packages are installed again because this environment holds copies of both applications.
