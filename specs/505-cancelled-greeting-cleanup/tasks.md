# Tasks: A call stopped after a cancelled greeting ends cleanly

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - The end of a call is reported correctly (P1)

**Goal**: A cancelled request that was never sent leaves nothing open.

**Independent test**: The two regression tests of T001.

- [X] T001 [US1] Reproduce `voice-endpoint` (FR-001) with `code/backend/tests/unit/test_admission.py::test_an_attempt_whose_own_time_ends_while_it_is_recorded_is_settled`; expected failure: the attempt stays open (`assert 0 == 1`); fix task T002
  Add only the two regressions of SC-001. The named test (gap A) runs for a model and a tool request, and lets the request's time end between the write and the read of its note. It also holds the later read back for at most a second and requires that the cancel returns before that (FR-003). `test_a_voice_stop_waits_for_the_settlement_of_an_unsent_greeting` in `code/backend/tests/contract/test_voice_endpoint.py` (gap B, FR-005) stops a call while the settlement holds the session's lock, and lets it go on only after the stop closed the model adapter.
  Check: `uv run --project code/backend --locked python -m pytest code/backend/tests/unit/test_admission.py code/backend/tests/contract/test_voice_endpoint.py -k "own_time_ends or stop_waits_for_the_settlement" -q` fails with the open attempt and with `'pending' == 'complete'`, and with nothing else. With a temporary change that isn't committed, which blocks the service for 0.5 seconds after a greeting's note, the unchanged load test fails with `'pending' == 'complete'` as in the failed run (SC-002).
- [X] T002 [US1] Fix `voice-endpoint` (FR-001) in `code/backend/src/caller_runtime/services/admission.py`; rerun `code/backend/tests/unit/test_admission.py::test_an_attempt_whose_own_time_ends_while_it_is_recorded_is_settled`
  In the same commit, correct gap B in `code/backend/src/caller_runtime/adapters/foundry_text.py` and `code/backend/src/caller_runtime/services/conversation.py` (FR-005), and change the check in `code/backend/tests/load/test_greeting_capacity.py` (FR-004), all as the plan describes. Don't change the tests of T001.
  Check: the T001 command passes, and so does `uv run --project code/backend --locked python -m pytest code/backend/tests/unit/test_admission.py code/backend/tests/contract/test_voice_endpoint.py code/backend/tests/load/test_greeting_capacity.py -q` (FR-002: the existing tests for requests that were sent). With temporary changes that aren't committed: the load test passes with the same block as in T001 (SC-002) and fails when an attempt stays open, and a stop with an unreachable record still ends after about ten seconds (FR-003). `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. Project checks must be
green before merge.
