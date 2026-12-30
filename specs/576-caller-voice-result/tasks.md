# Tasks: The log keeps the result of a simulated caller's side

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - The log shows which calls failed (P1)

**Goal**: The event says how the caller's side ended, also if the goodbye fails.

**Independent test**: The regression of T001.

- [ ] T001 [US1] Reproduce `ws-v1evaluationcaller-voice-runtime` (FR-001) with `code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_regular_ending_stays_when_the_console_is_gone_before_ended`; expected failure: the event is `failure` with the reason `failed`; fix task T002
  Two cases (SC-001): the console sends `stop`, and the time limit is reached. In both, sending fails from then on, as on a real server whose other side has closed. The one event must be `success` with the reason `stopped` or `time_limit`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py -k gone_before_ended` fails for both cases because of the outcome and the reason.
- [ ] T002 [US1] Fix `ws-v1evaluationcaller-voice-runtime` (FR-001) in `code/backend/src/caller_runtime/api/caller_voice.py`; rerun `code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_regular_ending_stays_when_the_console_is_gone_before_ended`
  Guard the goodbye as the plan describes. In the same commit, add the edge cases to the same test file: a goodbye that takes longer than one second, after `stop` and after the time limit, closes with code 1000 and keeps the result (FR-003); a handler that is cancelled during the goodbye keeps the result (FR-001). `test_every_failure_frees_the_place` gets a case in which the voice model fails, and checks that each cause is a `failure` with the reason `disconnected` for the broken connection and `failed` for the others (FR-002). Don't change the test of T001.
  Check: the T001 command passes for both cases, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py`. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. Project checks must be green
before merge.
