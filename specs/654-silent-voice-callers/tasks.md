# Tasks: Simulated voice callers speak in every turn

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not
here. Each check comes from [quickstart.md](quickstart.md).

## Phase 1: User Story 1 - The caller speaks in every turn (P1)

**Goal**: The voice is asked to say the words. This alone repairs the calls.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `specs/363-voice-callers/spec.md#FR-003` with `code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_voice_that_only_speaks_when_asked_says_every_turn`; expected failure: no sound of the caller arrives, because its words were only sent as guidance; fix task T002
  The stand-in for the voice confirms `session.instructions.append` and stays silent, as the real one does. It makes sound for `session.commentary.append`. The caller has two turns and is heard in both (FR-001, SC-001). The wait for the sound has a short limit, so the test fails and doesn't hang.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py -k only_speaks_when_asked` fails because no sound arrives. The other tests of the file pass.
- [X] T002 [US1] Fix `specs/363-voice-callers/spec.md#FR-003` in `code/backend/src/caller_runtime/api/caller_voice.py`; rerun `code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_voice_that_only_speaks_when_asked_says_every_turn`
  First change the tests of that file that expect `session.instructions.append`: the voice gets the same marked parts of at most 500 bytes, in order and complete, as `session.commentary.append` without a delegation, and no guidance (FR-002). The tests for drops keep their results (FR-004, SC-004). In `code/e2e/tests/test_live_journey.py`, the class `Voice` says the text between `<say>` and `</say>` when it arrives as commentary, and only confirms `session.instructions.append`. Then change the event as the plan describes, and "Only the given words" in `docs/conversation-endpoints.md` (FR-008). Don't change the test of T001.
  Check: the T001 command passes, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/unit/test_caller_voice.py`. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push, and the journey passes in Project checks.

## Phase 2: User Story 2 - Words without sound get a second attempt (P2)

**Goal**: The runtime repeats unheard words once, notices a silent caller and logs the numbers.

**Independent test**: The caller's side of the runtime with a voice of each kind.

- [X] T003 [US2] Add the second attempt, the count of silent turns, the reason `caller_silent` and the three log fields in `code/backend/src/caller_runtime/api/caller_voice.py`, `code/backend/src/caller_runtime/api/connection.py` and `code/backend/src/caller_runtime/observability.py` (FR-002 to FR-007)
  First add tests to `code/backend/tests/contract/test_caller_voice_endpoint.py`, with a shorter time for the sound. One table has the voices, each with the attempts that were sent and the three numbers: one that starts late, but in time; one that is silent once; one that is silent always, which ends with `caller_silent` after two turns (SC-002, SC-003). More cases: a turn that is heard between two silent ones restarts the count; a drop between the attempts sends nothing more and neither counts nor restarts the count; a drop after both keeps the turn silent; sound after both attempts counts as said, and without it the text model is asked as if nothing had been said, also after a drop; words with marks inside are plain in the second attempt and in parts of at most 500 bytes; the longest start runs from the first attempt and is left out without sound; the log has no words. Then build it as the plan and `contracts/caller-silent.md` describe, with the fields `evaluation.caller_voice.second_attempts`, `evaluation.caller_voice.silent_turns` and `evaluation.caller_voice.longest_start_seconds` of `data-model.md`, and describe it in `docs/conversation-endpoints.md` (FR-008).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/unit/test_caller_voice.py tests/unit/test_connection_contract.py tests/unit/test_observability.py` passes; the new cases fail without the change. `ci.py check` passes as in T002.

## Phase 3: User Story 3 - A silent caller isn't Allegro's fault (P2)

**Goal**: The console stores the reason, shows it, and waits long enough for a goodbye.

**Independent test**: A call with a runtime that reports the reason, and the pages that show it.

- [X] T004 [US3] Store and show the reason `caller_silent`, and wait up to 10 seconds for a goodbye, in `code/management/management_app/services/voice_conversation.py`, `code/management/management_app/models/evaluation_runs.py`, `code/management/management_app/services/caller_tries.py`, `code/management/management_app/state/caller_try.py`, `code/management/management_app/state/run_view.py` and `code/management/management_app/components/caller_try.py` (FR-006, FR-009, FR-010)
  First add tests. In `code/management/tests/unit/test_voice_conversation.py`: the reason in the table of `test_the_caller_side_can_end_the_call`; a silent goodbye that ends after 10 seconds as the caller decided; and one where the runtime reports `caller_silent` after 8 seconds, so the call fails. In `code/management/tests/unit/test_callers_state.py`: the panel of a try, the list of recorded calls and the dialog of a conversation show "Error" with the sentence of FR-010 for this reason, the button says "Try again", the call counts as an error, and another failure keeps its sentence. Then change the code as the plan describes, with `CallerItem.reason` and `TryItem.reason` of `data-model.md`. Describe the sentence in `docs/management-frontend.md`, and in `docs/runbooks/evaluation.md` that an older image can't read calls with this reason (FR-008).
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_voice_conversation.py tests/unit/test_callers_state.py` passes; the new cases fail without the change. `ci.py check` passes as in T002.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 follows T002, because both
change the same files. T004 follows T003 and uses its reason. Project checks must be green
before merge. SC-005 is checked by a person after the deployment to `int`.
