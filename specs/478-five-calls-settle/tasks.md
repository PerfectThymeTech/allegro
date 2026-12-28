# Tasks: Five calls can store their changes at the same moment

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - No call loses its change to the others (P1)

**Goal**: Five calls that write in step all store their change.

**Independent test**: The regression test of T001.

- [X] T001 [US1] Reproduce `guarantees` G1 (FR-015 of feature 008) with `code/backend/tests/unit/test_admission.py::test_five_calls_in_step_each_settle_and_release`; expected failure: one of five settlements ends with `authority_conflict`; fix task T002
  Add only this test. It holds each write on an event until every unfinished call waits with one, settles five requests in step, then frees five slots in step (SC-001).
  Check: `uv run --project code/backend --locked python -m pytest code/backend/tests/unit/test_admission.py -k five_calls_in_step -q` fails at the settlement.
- [X] T002 [US1] Fix `guarantees` G1 in `code/backend/src/caller_runtime/services/admission.py`; rerun `code/backend/tests/unit/test_admission.py::test_five_calls_in_step_each_settle_and_release`
  Add `AUTHORITY_ATTEMPTS = 10` with a comment that says why, and use it in the loops of `reserve`, `_change`, `fence_for_cleanup`, `release` and `heartbeat`. Change nothing else in them (FR-001 to FR-003). In the same commit, adapt `test_admission_conflicts_are_four_attempts_without_replacing_session`: it expects ten writes, and its name no longer says four.
  Check: the T001 command passes, `grep -n "range(4)" code/backend/src/caller_runtime/services/admission.py` finds nothing, and `uv run --project code/backend --locked python -m pytest code/backend/tests/unit/test_admission.py -q` passes. The diff of `admission.py` shows only the constant, its comment and the five loop lines, so no deadline changes and no waiting is added (FR-002, FR-003). `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Phase 2: User Story 2 - The load test fails only for a real fault (P2)

**Goal**: The load test waits for the five requests, not for a fixed time.

**Independent test**: The five requests run 0.3 seconds longer after their release.

- [X] T003 [US2] Correct `test_slow_welcome_agent_cancels_every_voice_greeting_and_keeps_sessions_listening` in `code/backend/tests/load/test_greeting_capacity.py` (FR-004, SC-002)
  Hold the requests with `hold_greeting`. Replace the release and the fixed 0.2 seconds with `finish_greeting` for each of the five calls. Keep every existing check in its place.
  Check: first with only `hold_greeting` in place, the test fails with `'pending' == 'complete'`, as in the merge queue. After the change, `uv run --project code/backend --locked python -m pytest code/backend/tests/load/test_greeting_capacity.py -q` passes. With one request that is never settled (a temporary change, not committed), the test fails. Then `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 doesn't depend on
them. Project checks must be green before merge.
