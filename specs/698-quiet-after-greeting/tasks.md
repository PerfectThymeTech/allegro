# Tasks: After the greeting, the voice waits for the caller

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not
here. Each check comes from [quickstart.md](quickstart.md).

## Phase 1: User Story 2 - The greeting is said as it was written (P1)

**Goal**: The voice is asked to read the greeting exactly, and then to stop and listen. This
is part 1 of the plan and comes first, because every known case began at the end of the
greeting.

**Independent test**: The regression of T001.

- [X] T001 [US2] Reproduce `specs/006-modality-aware-agents/research.md#r1-voice-greeting-sequence` (its FR-001) with `code/backend/tests/contract/test_voice_endpoint.py::test_voice_session_greets_after_ready_through_general_commentary`; expected failure: the greeting goes to the voice without the request to read it exactly and then to listen; fix task T002
  Change this existing test (FR-002, SC-001). Each part starts with the words to read exactly and has its text between `<say>` and `</say>`. The texts together are the greeting, complete and once. Only the last part ends with the request to stop and listen. No part is longer than 500 bytes; the long greeting now needs 4 parts. Add a third case: a greeting with `</say>`, `<` and `>` inside arrives without them, and its other words stay. Compare the first part before waiting for more, so that the test fails at once and doesn't wait.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py -k greets_after_ready` fails because the words to read exactly are missing. The other tests of the file pass.
- [X] T002 [US2] Fix `specs/006-modality-aware-agents/research.md#r1-voice-greeting-sequence` (its FR-001) in `code/backend/src/caller_runtime/services/speech_parts.py` and `code/backend/src/caller_runtime/api/voice.py`; rerun `code/backend/tests/contract/test_voice_endpoint.py::test_voice_session_greets_after_ready_through_general_commentary`
  First change the expected words in `test_voice_greeting_says_once_that_it_is_an_ai` and `test_own_words_are_said_in_the_voice_greeting` of the same file, and in `test_a_call_greets_in_its_language` of `code/backend/tests/integration/test_live_composition.py` (FR-003). In `code/e2e/tests/test_live_journey.py`, the class `Voice` says only the text between the marks and confirms a message only if it has an event ID. Then add `greeting_parts` and use it in `greet_once` as part 1 of the plan describes. The history and the records keep the plain greeting, and answers, goodbyes and the question after a long silence are sent as today (FR-004). Describe it in `docs/conversation-endpoints.md`, in the bullet "Greeting" and in the sequence diagram (FR-007). Don't change the test of T001.
  Check: the T001 command passes, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py tests/integration/test_live_composition.py tests/integration/test_idle_question.py tests/integration/test_voice_wait_feedback.py tests/integration/test_voice_session_end.py tests/integration/test_voice_records.py`. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push, and so does `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`, here or in Project checks. The journey passes in Project checks.

## Phase 2: User Stories 1 and 3 - The rule for silence, for shipped texts only (P1, P2)

**Goal**: The shipped voice text names a greeting, a question and an answer. Earlier shipped
texts are still recognized, and own texts stay. This is part 2 of the plan.

**Independent test**: The test of the listening rules in the console, and the test of the
shipped texts in the runtime.

- [X] T003 [US1] [US3] Extend the rule for silence in `code/backend/src/caller_runtime/services/modality_defaults.py` and `code/management/management_app/services/default_prompts.py` (FR-001, FR-005, FR-006, SC-002, SC-003)
  First change the expected rules in `test_the_voice_listens_waits_and_stops_when_interrupted` of `code/management/tests/unit/test_default_voice_rules.py` and see it fail, because the text names only a question. Then change the lines exactly as part 2 of the plan shows, in both copies. In the same commit, keep the replaced text as `code/backend/tests/fixtures/shipped_voice_texts/2027-01-01.txt` and append the hash of the new text to `SHIPPED_VOICE_HASHES`. Existing tests then prove that the text isn't longer than the replaced one, that both copies are equal, and that all shipped texts get the words of each voice model while an own text stays. Describe the rule in the bullet "Listening" of `docs/configuration-guide.md` (FR-007).
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_voice_rules.py tests/unit/test_default_prompts.py` and `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_modality_defaults.py` pass. `ci.py check` and `verify_docs.py` pass as in T002.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 depends on neither, and each
part can be reverted alone. Project checks must be green before merge. SC-004 is checked by a
maintainer after the deployment to `int`.

## Phase 3: Convergence

- [X] T004 [US2] Prove in `code/backend/tests/integration/test_live_composition.py` that the history of a call keeps the plain greeting, without the words around it, per plan: plain history (partial)
  Extend `test_a_call_greets_in_its_language`. Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_live_composition.py -k greets_in_its_language` passes, and fails while `greet_once` records the words that the voice gets. Record the result in the gate ledger.
