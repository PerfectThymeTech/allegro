# Tasks: Console v2 · Simulated callers: voice callers

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/caller-voice.md](contracts/caller-voice.md), [quickstart.md](quickstart.md)

Merge `main` before the first task and before the last push, because #482 changes neighboring
files. Each task is one pushed commit. Write its tests first and see them fail. Results go to the
ledger's history, not here.

If the work needs more than these tasks, T001 to T003 come first, and T004 and T005 are named as the rest.

## Phase 1: One call from start to end (US1)

- [X] T001 [US1] Add `WS /v1/evaluation/caller-voice` in `code/backend/src/caller_runtime/api/caller_voice.py`, with its messages, spoken rules and answer check in `domain/caller_voice.py`, the start for a caller in `composition.py`, the permit field in `domain/conversation.py` and `code/management/management_app/models/test_session.py`, the signed examples in `code/contracts/permit_vector.py`, and the log line in `metrics.py` and `observability.py`. Describe it in `docs/conversation-endpoints.md` and `code/contracts/README.md`. (FR-003, FR-004, FR-014, FR-015, FR-016)
  - Tests first in `code/backend/tests/contract/test_caller_voice_endpoint.py` and `tests/unit/test_caller_voice.py`: a caller speaks the model's words in its language, with another voice than the live version, also when that has the first one; each permit works only on its own path; a full runtime and a second caller are refused; the longest allowed `heard` and a caller with 4,096 quotation marks are accepted, and longer ones refused; a caller that is silent for longer than the limit of silence stays connected while the app sends `ping`; it ends at 10 minutes as `time_limit` without a goodbye; the voice model gets silence; an unusable answer, 10 seconds without a message, `stop` and a lost connection free the slot; a delegation event causes no model request, no tool call and no change of agent; instructions that don't match the hash, a permit used twice, an expired permit, and a missing or wrong workload token are refused before a voice session opens; a permit with `recording` and the new field is refused by the verifier; the wait for the first message and the open connections are limited; the caller's side leaves no conversation record or recording; instructions, words and sound are in no log or trace. Extend `tests/contract/test_permit_vector.py` in both apps and `tests/contract/test_route_inventory.py`.
  - Check: `uv run --locked pytest tests/unit/test_caller_voice.py tests/contract/test_caller_voice_endpoint.py tests/contract/test_voice_endpoint.py tests/contract/test_permit_vector.py tests/contract/test_route_inventory.py` passes in `code/backend`, and `tests/contract/test_permit_vector.py` in `code/management`.
- [ ] T002 [US1] Hold a voice call in `code/management/management_app/services/voice_conversation.py` over the two connections in `adapters/caller_voice_client.py`: clock, parts with times, turns and every ending. Start, keep and end it through `services/caller_tries.py`, `services/evaluation_talk.py` for the permits, `models/evaluation_runs.py` and `composition.py`. (FR-001, FR-002, FR-003, FR-006, FR-007, FR-008, FR-011, FR-012, FR-013, FR-014, FR-015, FR-016)
  - Tests first in `code/management/tests/unit/test_voice_conversation.py` with a fake clock: parts and times, words by order of arrival with late and unplayed ones, words that run ahead of their sound without changing any time, a change of the agent within speech, a slow moment within the runtime's credit, a long answer of Allegro with the regular `ping`, `wait`, each ending of the plan for both sides, a goodbye that was played to its end and names the Goodbye agent, and that the first ending wins. In `tests/integration/test_voice_calls.py` with a stand-in for the runtime: a call is kept with its times; **End call** cuts a speaking side within two seconds, also from another instance; a call takes two of the three places and gives both back, and with a dataset run in progress it is refused unless two are free; a second call, a full runtime and a refused second side start nothing; the call works without recordings, and none is requested with active storage; testers and others can't start or end; no content in logs or audit records; without the setting nothing starts.
  - Check: `uv run --locked pytest tests/unit/test_voice_conversation.py tests/integration/test_voice_calls.py tests/integration/test_caller_tries.py tests/integration/test_live_composition.py` passes in `code/management`.
- [ ] T003 [US1] Offer voice calls in the panel in `code/management/management_app/state/caller_try.py` and `components/caller_try.py`: start, parts by start time, **End call**, the note "Only the transcript is kept", and reading as a tester (US4). Update `docs/management-frontend.md`, and `docs/architecture.md` with the flow of a voice call, the exact times, the words at the edge of an interrupted part, and the early end with 10 minutes. (FR-001, FR-008, FR-009, FR-011, FR-012, FR-017, FR-018)
  - Tests first in `code/management/tests/unit/test_callers_state.py`: a voice caller can be started, a call that is starting or running, the note, and a tester without start and end. Extend the journey in `tests/browser/test_callers.py` with a voice call.
  - Check: `uv run --locked pytest tests/unit/test_callers_state.py tests/browser/test_callers.py` passes in `code/management`.

## Phase 2: Interruptions (US2)

- [ ] T004 [US2] Let the caller interrupt by its setting in `code/management/management_app/services/voice_conversation.py`, as in the plan's table. (FR-005, FR-006)
  - Tests first in `code/management/tests/unit/test_voice_conversation.py`: "None" never; "Once, during amounts" at the first number in digits, else in the third answer, and only once; "Often" every second answer; other text as the model says; if Allegro finishes first, the caller just speaks and the next answer is tried; an interruption is visible in the times.
  - Check: `uv run --locked pytest tests/unit/test_voice_conversation.py tests/integration/test_voice_calls.py` passes in `code/management`.

## Phase 3: Listen in (US3)

- [ ] T005 [US3] Add `WS /v1/console/caller-calls/{number}/audio` in `code/management/management_app/api/caller_audio.py`, the mixed sound in `services/voice_conversation.py`, the route in `observability.py`, and the switch with its playback in `components/caller_listen_js.py`, `components/caller_try.py` and `state/caller_try.py`. Update `docs/management-frontend.md` and `docs/testing.md`. (FR-010, FR-011, FR-015, FR-016, FR-017)
  - Tests first in `code/management/tests/contract/test_caller_audio.py`: an editor alone and a tester alone hear both sides; others, a missing or foreign origin, an application token and a sixth listener are refused, all but the last before the number is looked up; a sign-out while listening closes it; a slow or leaving listener doesn't change the call; it ends with the call; a call that this instance doesn't hold is refused, and the page says so. Extend the journey in `tests/browser/test_callers.py`: off at first, on and off with the keyboard, both themes with axe, 320 px.
  - Check: `uv run --locked pytest tests/contract/test_caller_audio.py tests/unit/test_callers_state.py tests/browser/test_callers.py` passes in `code/management`, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.

## Order and coverage

Tasks run in order. The first usable result is there after T003: a call with transcript, times and end.

| Requirements | Tasks |
| --- | --- |
| FR-001 | T002, T003 |
| FR-002 | T002 |
| FR-003 | T001, T002 |
| FR-004 | T001 |
| FR-005 | T004 |
| FR-006 | T002, T004 |
| FR-007 | T002 |
| FR-008 | T002, T003 |
| FR-009, FR-018 | T003 |
| FR-010 | T005 |
| FR-011 | T002, T003, T005 |
| FR-012 | T002, T003 |
| FR-013 | T002 |
| FR-014 | T001, T002 |
| FR-015, FR-016 | T001, T002, T005 |
| FR-017 | T003, T005 |
