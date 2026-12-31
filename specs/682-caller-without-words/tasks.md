# Tasks: A simulated caller that says nothing for a moment stays in the call

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not
here. Each check comes from [quickstart.md](quickstart.md). Before each push,
`uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes, and
after a change of the documents also
`uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`.

## Phase 1: User Story 1 - A caller can say nothing for a moment (P1)

**Goal**: A caller that goes on without words waits. This alone repairs the seen failure.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `specs/363-voice-callers/spec.md#FR-007` with `code/backend/tests/contract/test_caller_voice_words.py::test_a_caller_that_goes_on_without_words_waits`; expected failure: the call ends with `caller_failed`, because `go_on` with an empty message is refused; fix task T002
  The stand-in for the text model answers the first turn with `go_on` and an empty message, and the second one with words. The first gives `turn` with `next: "wait"`, one request and no sound. The second is spoken (FR-001, SC-001).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_words.py` fails because the connection closes with `caller_failed`.
- [X] T002 [US1] Fix `specs/363-voice-callers/spec.md#FR-007` in `code/backend/src/caller_runtime/domain/caller_voice.py`; rerun `code/backend/tests/contract/test_caller_voice_words.py::test_a_caller_that_goes_on_without_words_waits`
  First change `code/backend/tests/unit/test_caller_voice.py`: `go_on` with an empty message, with only spaces and with only marks that are never spoken gives `wait`, and `goal_reached` and `gave_up` without words stay as they are. Then change the check as the plan describes, and say in `docs/conversation-endpoints.md` that such a caller waits (FR-007). Don't change the test of T001.
  Check: the T001 command passes, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_caller_voice.py tests/contract/test_caller_voice_endpoint.py`.

## Phase 2: User Story 2 - One bad answer doesn't end the call (P1)

**Goal**: The model is asked once more, in calls and in text conversations.

**Independent test**: The table of T003 with a stand-in that gives one answer after the other.

- [X] T003 [US2] Add `asked_twice` in `code/backend/src/caller_runtime/services/judging.py` and use it there for text and in `code/backend/src/caller_runtime/api/caller_voice.py` for calls (FR-002 to FR-004, FR-006)
  First add one short table to `code/backend/tests/contract/test_caller_voice_endpoint.py`, with shorter times. The call goes on after one answer that can't be used, after one busy model and after one that can't be reached; the last two wait before the second request. It ends with `caller_failed` after two unusable answers, and after an answer that takes all of the time, without a second request. Both requests have the same conversation, with Allegro's words once (SC-002, SC-003). One more case: a second request over the limit of requests isn't sent, and the call ends with `work_limit`. In `code/backend/tests/contract/test_caller_turn_endpoint.py`, one unusable answer and one `go_on` without words are each followed by a good one, which the console gets in the same response (SC-004); a busy model is asked only once, and so is one after whose first answer no conversation slot is free: the console then gets `capacity_unavailable`. Then build it as the plan and `contracts/caller-answer.md` describe, with the table of `data-model.md`, and describe the second request for calls and text in `docs/conversation-endpoints.md` (FR-007).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_words.py tests/contract/test_caller_voice_endpoint.py tests/contract/test_caller_voice_silence.py tests/contract/test_caller_turn_endpoint.py tests/contract/test_judge_endpoint.py` passes; the new cases fail without the change.

## Phase 3: User Story 3 - The log says why the model ended the call (P2)

**Goal**: `evaluation.caller_voice` names the fixed code.

**Independent test**: The test of T004.

- [ ] T004 [US3] Add `evaluation.caller_voice.refusal` of `data-model.md` in `code/backend/src/caller_runtime/api/caller_voice.py` and `code/backend/src/caller_runtime/observability.py` (FR-005)
  First add one test to `code/backend/tests/contract/test_caller_voice_endpoint.py`: after an unusable answer and then a busy model, the event has `failed` and `capacity_unavailable`; for a conversation that is too long it has `too_long` after no request; a call that was stopped while it waited to ask a busy model again has no `refusal`, and no second request was sent. No event has text of the conversation (SC-003, SC-005). Then build it as the plan describes, and describe the field in `docs/conversation-endpoints.md` (FR-007).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/unit/test_observability.py` passes; the new test fails without the change.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 follows T002, and T004 follows
T003, because they change the same files. Project checks must be green before merge.
