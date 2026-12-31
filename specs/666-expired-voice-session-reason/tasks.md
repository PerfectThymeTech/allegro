# Tasks: An expired voice session always says that it expired

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
Each check comes from [quickstart.md](quickstart.md).

## Phase 1: User Stories 1 and 2 - The voice relay keeps the reason (P1)

**Goal**: An expiry that the voice relay notices first closes with 4401 on both endpoints, and
other endings keep their reason.

**Independent test**: The regression of T001 and the forced orders of T002.

- [X] T001 [US1] Reproduce `specs/003-codebase-simplification/contracts/conversation-endpoints.md#L23` with `code/backend/tests/contract/test_voice_endpoint.py::test_an_expiry_that_the_voice_relay_notices_first_closes_as_expired`; expected failure: the Test page closes with 4502 or 4403 instead of 4401 `session_expired`, because the voice relay replaces the reason; fix task T002
  The test lets the voice relay notice the expiry before any other part: once the call is ready, the relay's next read moves the synthetic clock by 121 seconds and then checks the session (FR-001, FR-004). One case only waits for the end. The other sends a `ping` right after the clock moved and also expects no `pong` (FR-002).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py -k voice_relay_notices_first` fails only because of the close code. The other tests of the file pass.
- [X] T002 [US1] Fix `specs/003-codebase-simplification/contracts/conversation-endpoints.md#L23` in `code/backend/src/caller_runtime/adapters/gpt_live.py`; rerun `code/backend/tests/contract/test_voice_endpoint.py::test_an_expiry_that_the_voice_relay_notices_first_closes_as_expired`
  First add tests. In `code/backend/tests/contract/test_voice_endpoint.py`: the relay notices the expiry while it sends the caller's sound. In `code/backend/tests/contract/test_caller_voice_endpoint.py`: the relay notices it while it reads an event, sends sound and sends words, all before the time of the call is used up. These fail before the change. The case for words also checks the reason that `append_context` itself passes on, because the close code alone is sometimes right by chance today. Two more cases in `test_voice_endpoint.py`, with `first_cause` in their names, pass before and after it (FR-003, US2): the session loses its authority, or the voice model closes, and the clock moves past the expiry before the connection is closed; the results stay 4403 `session_terminal` and 4502 `model_unavailable`. Then pass `session_expired` on in `send_audio`, `append_context` and `next_event`, as step 1 of the plan describes. Don't change the test of T001.
  Check: the T001 command passes, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py tests/contract/test_caller_voice_endpoint.py -k "expiry or first_cause"`. The existing tests of a lost authority and a failed voice model pass unchanged in `tests/integration/test_conversation.py` and `tests/unit/test_admission.py` (SC-003). `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Phase 2: User Story 1 - The work on a request keeps the reason (P1)

**Goal**: An expiry that the work on a request notices first also closes with 4401.

**Independent test**: The forced orders of T003.

- [X] T003 [US1] Pass the expiry on from the work on a request in `code/backend/src/caller_runtime/services/conversation.py` and `code/backend/src/caller_runtime/services/admission.py` (FR-001, FR-003, FR-004)
  First add tests that fail before the change. In `code/backend/tests/contract/test_voice_endpoint.py`: the work on a request notices the expiry first, at each of its three checks, and once a call stops with a timeout because the session expired; the Test page closes with 4401 `session_expired` each time. In `code/backend/tests/unit/test_conversation.py`: the session expires while a call to a customer system through the real `capability_client.py` is running, once so that the call finds the expiry itself and once so that it stops with a timeout, and the work passes `session_expired` on. Two more cases pass before and after the change: in `test_voice_endpoint.py`, with `first_cause` in its name, a call fails before the expiry and the clock moves past the expiry before the connection is closed, and the result stays 4502 `model_unavailable`; in `test_conversation.py`, a conversation in text mode that expires ends as today. Then change the code as step 2 of the plan describes, and add the sentence of the plan to the error rules in `docs/conversation-endpoints.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py tests/unit/test_conversation.py -k "expiry or first_cause"` passes; the new cases for an expired voice session fail without the change. `ci.py check` passes as in T002.

## Phase 3: User Story 3 - A reliable test (P2)

**Goal**: The test from the issue gives the same result every time.

**Independent test**: 50 runs in a row on a busy machine.

- [ ] T004 [US3] Run `code/backend/tests/integration/test_conversation.py::test_owned_socket_rejects_expired_session_even_for_heartbeat` 50 times in a row on a busy machine, unchanged (SC-002, FR-005)
  Run step 3 of `specs/666-expired-voice-session-reason/quickstart.md` and log the result with `gates.py log`. Compare the full diff: no waiting time in the runtime or in a test got longer. If a run fails, name the part that noticed the expiry first and correct it before this task is done.
  Check: step 3 of the quickstart prints `50 of 50 passed in a row`.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 follows T002, because both change
`test_voice_endpoint.py`. T004 follows T003. Project checks must be green before merge.
