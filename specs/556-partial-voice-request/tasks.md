# Tasks: A voice request with missing words is always marked as partial

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - The agent knows that words are missing (P1)

**Goal**: The caller's last words of a cut-off request are marked as partial, also if the
voice model spoke.

**Independent test**: The regression of T001.

- [ ] T001 [US1] Reproduce `delegation-handling` (FR-001) with `code/backend/tests/integration/test_conversation.py::test_a_cut_off_voice_request_is_partial_after_the_voice_model_spoke`; expected failure: the caller's words reach the agent without `[rest not transcribed]`; fix task T002
  Two cases at the voice endpoint (SC-001): the voice model speaks before the request arrives, and during the wait. In both, the caller's words end before the request's offset and the rest never arrives. The input of Routing must end with the caller's words with the mark, followed by the words of the voice model.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_conversation.py -k cut_off_voice_request` fails for both cases because the mark is missing.
- [ ] T002 [US1] Fix `delegation-handling` (FR-001) in `code/backend/src/caller_runtime/services/conversation.py`; rerun `code/backend/tests/integration/test_conversation.py::test_a_cut_off_voice_request_is_partial_after_the_voice_model_spoke`
  Add `mark_partial` to `code/backend/src/caller_runtime/domain/shared_history.py` and use it as the plan describes. In the same commit, add the edge cases to `code/backend/tests/integration/test_voice_delegation_context.py`: words split into several entries, with the last one still open or already recorded (FR-002); a handled request that stays unmarked when the next one has no words (FR-002); earlier words that never became a request (FR-001); words for a later request that were recorded before the earlier one was handled (FR-002); a transcript that catches up within the wait (FR-003); and missing words that arrive later as an entry of their own (FR-004). Don't change the test of T001.
  Check: the T001 command passes for both cases, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_conversation.py tests/unit/test_shared_history.py tests/integration tests/contract/test_voice_endpoint.py`. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. Project checks must be green
before merge.
