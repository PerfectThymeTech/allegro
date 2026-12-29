# Tasks: In voice calls, every request with words reaches an agent

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Stories 1 and 2 - Requests with and without words (P1, P2)

**Goal**: A voice request with words reaches the active agent without a model call
before it. A request without words reaches no agent.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `delegation-handling` (FR-001) with `code/backend/tests/integration/test_conversation.py::test_a_voice_request_reaches_routing_unless_it_has_no_words`; expected failure: the only model call is the check (`assert [None] == [True]`); fix task T002
  Turn the existing test of the check on this path, `test_owned_speech_correlates_verified_fragments_then_uses_shared_clarity_and_reasoning`, into this regression with two cases. A vague first request ("I have a problem with an invoice") causes exactly one model call, the streamed one of Routing, whose input ends with the caller's words, and its reply goes to the voice model (SC-001). A request of only spaces causes no model call and sends "Please clarify your request." (SC-002). The first case also expects `ready` and the second `invalid_input` in `test.delegation` (FR-005).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_conversation.py -k unless_it_has_no_words` fails for the vague request with that error, and the case without words passes.
- [X] T002 [US1] Fix `delegation-handling` (FR-001) in `code/backend/src/caller_runtime/services/conversation.py`; rerun `code/backend/tests/integration/test_conversation.py::test_a_voice_request_reaches_routing_unless_it_has_no_words`
  In the same commit, remove the check's field and arguments in `code/backend/src/caller_runtime/services/delegation.py` and `code/backend/src/caller_runtime/api/voice.py` (FR-002, FR-003), as the plan describes. Change the tests that expected the check, its call or its four seconds in `code/backend/tests/unit/`, `code/backend/tests/integration/`, `code/backend/tests/contract/` and `code/backend/tests/load/`, and remove their stand-in for it. In `code/backend/tests/integration/test_voice_delegation_context.py`, show that the agent gets the whole history, with the `partial` mark where the transcript hasn't caught up, and its own question when the caller replies (FR-004). Don't change the test of T001.
  Check: the T001 command passes for both cases, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_conversation.py tests/integration tests/contract/test_voice_endpoint.py tests/load` (FR-006: the existing tests of the instructions, the wait and the limits). `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Phase 2: Documentation

**Goal**: The maintained pages describe what the runtime does now.

- [ ] T003 [US1] Remove the check from `docs/architecture.md`, `docs/conversation-endpoints.md`, `docs/configuration-guide.md`, `docs/environments.md`, `docs/runbooks/monitoring.md` and `docs/runbooks/platform.md`, and say in `docs/capacity.md` that it is gone and won't be measured again (FR-007)
  Where a page explained the check, say that the active agent gets the request with the shared history and asks back itself, and that only a request without words is answered with the request to repeat it. Keep the start condition for structured output in `docs/configuration-guide.md`, without the check as its reason. Leave dated results as they are.
  Check: `git grep -niE "clarity|ambiguous co" -- docs` finds only the dated result in `docs/acceptance/allegro-platform-hardening.md` and, if it uses the word, the sentence in `docs/capacity.md` that the check is gone. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 follows T002.
Once #546 is merged, merge `main` as the plan describes and rerun the check of
T002. Project checks must be green before merge.
