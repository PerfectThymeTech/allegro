# Tasks: Test Lab says what is going on in a voice test

**Input**: [spec](spec.md), [plan](plan.md) and [contract](contracts/request-status.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
Merge `main` before T001. In a new environment run `<ci> prepare` and `<ci> frontend` once, where `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. `<backend>` is
`uv run --directory code/backend --no-sync python -m pytest -q`, and `<management>` is
`uv run --directory code/management --no-sync python -m pytest -q`.
No task changes `code/backend/src/caller_runtime/services/conversation.py`.

## Phase 1: User Story 1 - See that the request is being worked on (Priority: P1)

**Goal**: The status follows the call, and "Checking" shows during a request.

**Independent test**: Ask one question with a slow answer and watch the status.

- [X] T001 [US1] Reproduce `FR-004` with `code/management/tests/browser/test_lab_voice_status.py::test_the_voice_status_follows_the_call`; expected failure: the caller speaks, but the text is still "Listening… speak now" instead of "Hearing you"; fix task T002
  FR-004 is the one of `specs/132-test-lab-conversation`. The new file has its own small fixture: the Lab engine on a bare page with a stopped clock, a stand-in for the sound parts, and the markup of the status line. The named test goes through one voice test: Hearing you, Listening, Hearing you, Checking without and with seconds, Speaking for a remark, Checking with the seconds going on, the end of the request 1.3 seconds before the answer sounds (still Checking), Speaking for the answer, Listening, Muted, "Checking 7 s, muted", "Speaking, muted", and Hearing you after the voice while both speak. It checks each change within the time of FR-003, every announcement of FR-007, and that up to the end of the call the status sends nothing, writes nothing to the browser's storage and logs nothing to its console.
  A second test, `test_the_voice_status_stays_calm`, is one table: a pause of 500 ms of the caller and of the voice, one loud value, silent packets, muted replies, a second request, an end without an answer (Listening after 1.5 seconds), unmuting during a request, an unknown `state` (the test ends), and Stop, an end by the service, a failure and leaving the page, each during a request (nothing is left, no timer runs, and a new voice test starts at Listening).
  Check: `<management> tests/browser/test_lab_voice_status.py -k follows_the_call` fails for this reason.
- [X] T002 [US1] Fix `FR-004` in `code/management/management_app/components/lab_status_js.py` (new), `code/management/management_app/components/lab_audio_js.py`, `code/management/management_app/components/live_audio_js.py` and `code/management/management_app/pages/test_lab.py`, step 3 of the plan without the motion (FR-001 to FR-004, FR-007, FR-008, FR-010, FR-011) with the values of *Voice status* in `data-model.md`; rerun `code/management/tests/browser/test_lab_voice_status.py::test_the_voice_status_follows_the_call`
  Don't change the test file of T001. The page knows the event from now on, but nobody sends it before T004. Update the Test Lab section of `docs/management-frontend.md` with the states and the diagram of the plan, explain the states to testers under **Voice** in `docs/configuration-guide.md`, and add the new test file to `docs/testing.md`.
  Check: `<management> tests/browser/test_lab_voice_status.py tests/browser/test_test_lab.py tests/browser/test_test_lab_replay.py tests/browser/test_test_page.py` and `<ci> check` pass.
- [X] T003 [US1] Add the setting and send the event in `code/backend/src/caller_runtime/api/connection.py` and `code/backend/src/caller_runtime/api/voice.py`, step 1 of the plan with the flag of *Request open* in `data-model.md` (FR-009, FR-011, FR-012)
  Tests first, in the new `code/backend/tests/integration/test_request_status.py`: a request that is answered, that fails and that is dropped while the call goes on (its time ran out, or the goodbye began), each with one start and one end; a call that is stopped during a request (one start, at most one end, and the call's own end); a repeated message; a second request during the first (two starts, one end); a second request that the worker finishes while its acceptance still waits for the voice model, and a close during that wait (no end without a start, and none missing); a handover during a request; and no event without the setting. Send through the real connection, so that `server_control` checks the event, and also refuse a wrong `state` there. Check that the event has exactly the fields of the contract and isn't logged. In `code/backend/tests/unit/test_connection_contract.py`: the setting, its default and wrong types. Update "Settings", the voice events and the order of deployment in `docs/conversation-endpoints.md`.
  Check: `<backend> tests/integration/test_request_status.py tests/integration/test_turn_timing.py tests/unit/test_connection_contract.py tests/contract/test_voice_endpoint.py` and `<ci> check` pass.
- [X] T004 [US1] Ask for the event, check it and pass it on in `code/management/management_app/adapters/test_session_client.py` and `code/management/management_app/adapters/backend_connection.py`, step 2 of the plan (FR-009, FR-011, FR-012)
  Tests first, in the new `code/management/tests/unit/test_request_status.py`: both values reach the browser unchanged; a wrong value, a field too many and an event that nobody asked for end the test. In `code/management/tests/unit/test_backend_connection.py`: exactly the two keys are allowed. Expect the new setting for voice, and not for text, in `code/management/tests/integration/test_live_composition.py`. Add the setting and "runtime first, then console" to the paragraph about `turnTiming` in `docs/management-frontend.md`.
  Check: `<management> tests/unit/test_request_status.py tests/unit/test_turn_timing.py tests/unit/test_backend_connection.py tests/integration/test_live_composition.py tests/browser/test_test_page.py` and `<ci> check` pass.

## Phase 2: User Stories 2 and 3 - See the level, also without motion (Priority: P2, P3)

**Goal**: The bars show that the microphone picks up sound, and nobody is disturbed by them.

**Independent test**: Speak, mute, and repeat with reduced motion.

- [X] T005 [US2] [US3] Add the three bars in `code/management/management_app/components/audio_visuals.py`, `code/management/management_app/components/lab_status_js.py` and `code/management/management_app/pages/test_lab.py`, *Page* in the plan (FR-005, FR-006)
  Tests first, in `code/management/tests/browser/test_lab_voice_status.py`, on the real page with the made-up microphone: muting during Checking and Speaking keeps the text and the bars; the bars follow the level in Listening and Hearing you, are flat in Muted, and move for at most three rounds in Checking and Speaking. In light and dark and at 320 px: Axe finds nothing, the longest text ("Checking 125 s, muted") stays in one line, and the controls keep their place in every state. With reduced motion, nothing moves. Describe the bars in `docs/management-frontend.md`.
  Check: `<management> tests/browser/test_lab_voice_status.py tests/browser/test_test_lab.py` and `<ci> check` pass.

## Dependencies and execution order

T001 to T005, one after the other. T001 and T002 are pushed together, so that the branch stays green.
T004 needs T003: the console may ask only for what the runtime knows. After T004 the status is complete
without motion.

## Phase 3: Convergence

- [X] T006 [US1] Test the setting and both events through the real runtime and the real console in `code/e2e/tests/test_live_journey.py` per FR-012 (partial)
  With Console v2 on, a tester starts a voice test and the voice model hands over one request. Expected: the runtime accepts the settings that the console really sends, and the browser's connection gets `request.status` with `started` and then `ended`, each once and with exactly the fields of the contract. The test fails if the console doesn't ask, or if the runtime doesn't send. Name it in the end-to-end section of `docs/testing.md`. Record the results in the ledger.
  Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py e2e` and `<ci> check` pass.
