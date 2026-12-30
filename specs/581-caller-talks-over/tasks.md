# Tasks: Simulated callers don't talk over the agent

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not
here. Each check comes from [quickstart.md](quickstart.md).

## Phase 1: User Story 1 - A caller interrupts only on purpose (P1)

**Goal**: A caller that hasn't started to speak drops its words when the agent goes on.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `specs/363-voice-callers/spec.md#FR-005` with `code/management/tests/unit/test_voice_conversation.py::test_the_caller_listens_when_the_agent_goes_on_first`; expected failure: the caller's words are kept as a part that starts over the agent's second part; fix task T002
  A caller with the setting "None", as a table: the agent goes on before the words have arrived, after they have arrived but before they are heard, and before a goodbye (FR-001, SC-001). After the drop, the caller is asked again with everything it heard, and the dropped words are neither kept nor counted for the limit of turns (FR-002). `code/management/tests/voice_double.py` takes `drop` and lets sound of the dropped words arrive late; the other tests that use it still pass.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_voice_conversation.py -k goes_on_first` fails in every case, because the caller speaks over the agent or the call ends. `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_voice_conversation.py tests/integration/test_voice_calls.py` fails only there.
- [X] T002 [US1] Fix `specs/363-voice-callers/spec.md#FR-005` in `code/management/management_app/services/voice_conversation.py`; rerun `code/management/tests/unit/test_voice_conversation.py::test_the_caller_listens_when_the_agent_goes_on_first`
  First add a contract test of `drop` to `code/backend/tests/contract/test_caller_voice_endpoint.py`: words that weren't given yet stay unsaid, given words leave the conversation, the next `turn` waits for the end of the old sound, and another ID is refused. Then build `drop` as the plan and `contracts/caller-drop.md` describe, in `code/backend/src/caller_runtime/api/caller_voice.py`, `code/backend/src/caller_runtime/domain/caller_voice.py` and `code/management/management_app/adapters/caller_voice_client.py`. Describe it in `docs/conversation-endpoints.md` and `docs/architecture.md` (FR-008). Don't change the test of T001 or the tests for interruptions on purpose (FR-003, SC-002).
  Check: the T001 command passes, and so do `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_voice_conversation.py tests/integration/test_voice_calls.py` and `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/unit/test_caller_voice.py`. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Phase 2: User Story 2 - Only the given words are heard (P2)

**Goal**: The caller's voice is told to read exactly the given words.

**Independent test**: The caller's side of the runtime with a stand-in for the voice model.

- [X] T003 [US2] Give the words to the voice as text to read exactly, in `code/backend/src/caller_runtime/api/caller_voice.py` and `code/backend/src/caller_runtime/domain/caller_voice.py` (FR-004, FR-005)
  First change the tests that expect context: in `code/backend/tests/contract/test_caller_voice_endpoint.py`, the voice gets `session.instructions.append` with the exact form, long words in several parts of at most 500 bytes, in order and complete, and no context. A delegation still does no work. In `code/backend/tests/unit/test_caller_voice.py`, marks in the words are removed, also when they are nested, and the voice's instructions contain `Do not generate <|SpawnThinking|>`. Then change the code as the plan describes, and `docs/conversation-endpoints.md` with it (FR-008).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/unit/test_caller_voice.py` passes; the new expectations fail without the change. `ci.py check` passes as in T002.

## Phase 3: User Story 3 - A listening sound isn't held against the agent (P3)

**Goal**: The judge and the slowest answer leave listening sounds out.

**Independent test**: Calls with fixed times in the judge's table.

- [X] T004 [US3] Leave listening sounds out in `code/management/management_app/services/turn_taking.py` (FR-006, FR-007, SC-003)
  First add rows to the table in `code/management/tests/unit/test_turn_taking.py`: "Mm-hmm" and then "Okay." while the agent goes on, also in a pause of less than 1 second; a Hindi and a Korean sound; and as today: "Yes" and "Stop" over the agent, a sound of more than 1 second, three words, "Okay." after the end of an answer, a sound that begins before the agent, and real words after a listening sound. Each row checks the verdict and the slowest answer. Then add the function and the list of `data-model.md`, and describe listening sounds in `docs/management-frontend.md` and in the part on Turn-taking of `docs/architecture.md` (FR-008).
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_turn_taking.py` passes; the rows with a listening sound fail without the change. `ci.py check` passes as in T002.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 follows T002, because both
change the same files. T004 depends on nothing. Project checks must be green before
merge. SC-004 is checked by a person after the deployment to `int`.

## Phase 4: Convergence

- [X] T005 Let the stand-in for the voice model in `code/e2e/tests/test_live_journey.py` take the words as text to read exactly, per FR-004 (partial)
  The class `Voice` confirms `session.instructions.append` as the real service does and says only the text between `<say>` and `</say>`. The way of the agent's greeting stays as it is, and no expectation of the journey changes.
  Check: with both apps newly installed from this checkout, `uv run --directory code/e2e --no-sync python -m pytest -q tests -k simulated_caller` fails before the change and passes after it. Record the result in the ledger history.
