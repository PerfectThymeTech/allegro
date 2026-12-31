# Tasks: Allegro's first words react to the caller

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
The exact texts and the list of sounds are in [research.md](research.md). After each task, also
run `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and, because
documents change, `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`.
Both pass, except that T001 leaves its own test failing until T002.

## Phase 1: User Stories 1 and 4 - The first words fit what I said, stored texts stay (P1)

**Goal**: The default voice text asks for a short reaction and allows words about checking only
before a lookup. Only a version without a stored voice text gets it.

**Independent test**: The regression of T001, and the existing test of stored texts named in T002.

- [X] T001 [US1] Reproduce `FR-003` of feature 583 (FR-001, FR-002, FR-003, FR-004, FR-013) with `code/management/tests/unit/test_default_voice_rules.py::test_the_voice_reacts_first_and_mentions_checking_only_before_a_lookup`; expected failure: the default voice text has no rule to react first; fix task T002
  The test looks in `VOICE_INSTRUCTIONS` for the new rules of [research.md](research.md#the-new-voice-text): react first or start with the answer, the four examples with "not phrases to repeat", mention checking only before a lookup and never in two answers in a row, and never promise or guess a result. It also checks that "Sure, one second." is gone.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_voice_rules.py -k reacts_first` fails because the rule to react first is missing.
- [X] T002 [US1] Fix `FR-003` of feature 583 (FR-001, FR-002, FR-003, FR-004, FR-008, FR-012, FR-013) in `code/management/management_app/services/default_prompts.py` and `code/backend/src/caller_runtime/services/modality_defaults.py`; rerun `code/management/tests/unit/test_default_voice_rules.py::test_the_voice_reacts_first_and_mentions_checking_only_before_a_lookup`
  Put the new text into both copies. In the same commit: keep the replaced text as `code/backend/tests/fixtures/shipped_voice_texts/2026-12-30.txt` and append the hash of the new one to `SHIPPED_VOICE_HASHES`; add a test to `code/backend/tests/contract/test_modality_defaults.py` that the new text isn't longer than this fixture; in `test_the_voice_answers_first_and_promises_nothing_early`, keep only the part about `VOICE_PLATFORM_RULES`; and update *Answers* in `docs/configuration-guide.md`. Don't change the test of T001.
  For User Story 4, no application code changes. The existing `test_only_a_shipped_voice_text_gets_the_words_for_the_model` in `code/backend/tests/integration/test_live_composition.py` starts a call without a stored text, with every earlier default and with an editor's texts. It takes the new fixture by itself and must pass unchanged. "Restore default" removes the stored text, so a restored version is the first of these cases.
  Check: the T001 command passes, and so do `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_voice_rules.py tests/unit/test_default_prompts.py` and `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_modality_defaults.py tests/integration/test_live_composition.py tests/unit/test_agent_composition.py`.

## Phase 2: User Story 2 - One honest answer about being an AI (P2)

**Goal**: Words that the voice has already spoken count as said.

**Independent test**: The tests of T004.

- [X] T004 [US2] Tell agents in a call, and the voice, what already counts as said (FR-005, FR-006, FR-009) in `code/backend/src/caller_runtime/domain/configuration.py`, `code/backend/src/caller_runtime/services/conversation.py` and `code/backend/src/caller_runtime/domain/ai_introduction.py`
  First write the tests and see them fail: in `code/backend/tests/contract/test_voice_endpoint.py`, each agent step of a call has `ALREADY_SAID` once, before `PASSED_ON` after a handover, and the goodbye doesn't have it; in `code/backend/tests/unit/test_conversation.py`, a text conversation doesn't have it; in `code/backend/tests/unit/test_agent_composition.py`, instructions at the size limit still fit with the note, alone and together with each other note; in `code/backend/tests/unit/test_ai_introduction.py`, `voice_rule` has the new sentence with and without own words. Then add the note as the last entry of `REQUEST_NOTES`, add it in `_request_note` for calls, and add the sentence to `voice_rule`. Adapt other tests only where they pin the exact instructions of a call. In the same commit, describe it in *Honest answers* in `docs/configuration-guide.md` and next to *Never again* in `docs/conversation-endpoints.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_agent_composition.py tests/unit/test_ai_introduction.py tests/unit/test_conversation.py tests/unit/test_configuration_cache.py tests/integration/test_live_composition.py tests/contract/test_voice_endpoint.py tests/contract/test_text_endpoint.py` passes.

## Phase 3: User Story 3 - A clean written conversation (P3)

**Goal**: No mark for a known sound is shown, kept or read by a model.

**Independent test**: The tests of T005.

- [X] T005 [US3] Remove the marks for known sounds (FR-007) in the new `code/backend/src/caller_runtime/domain/sound_marks.py`, used by `code/backend/src/caller_runtime/adapters/gpt_live.py`, and skip empty pieces in `code/backend/src/caller_runtime/api/voice.py`
  First write the tests and see them fail. One table in the new `code/backend/tests/unit/test_sound_marks.py` covers the cases of [data-model.md](data-model.md#written-words-of-a-call), a mark split at every position, capital letters, a hyphen, two marks in a row, other words in brackets, an open bracket that never becomes a mark, and text without a bracket that goes out at once. `code/backend/tests/contract/test_gpt_live.py` covers both speakers in turn without mixing their pieces, and the limit of a piece. `code/backend/tests/contract/test_voice_endpoint.py` covers that a piece with only a mark shows no line, doesn't interrupt, and leaves the caller's earlier words in the request. `code/backend/tests/contract/test_caller_voice_endpoint.py` covers a simulated caller. In the same commit, say in `docs/conversation-endpoints.md` which marks are removed from `transcript.delta` and the history.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_sound_marks.py tests/contract/test_gpt_live.py tests/contract/test_voice_endpoint.py tests/contract/test_caller_voice_endpoint.py tests/unit/test_wait_feedback.py tests/unit/test_idle_question.py` passes. The last two files are unchanged (FR-011).

## Dependencies and execution order

T001, T002, T004, T005, in this order. There is no T003: the analysis merged it into T002.
T001 and T002 are pushed together. T004 and T005 don't depend on the others, but they change the same
tests and documents, so no task runs in parallel. `Project checks` must be green before the
merge.

After the merge and the deployment, and before the release, the maintainer records the run in
`int` (FR-010, SC-001 to SC-003, step 5 of [quickstart.md](quickstart.md)).
