# Tasks: A cancelled voice start frees its test slot at once

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - Start again at once (P1)

**Goal**: A voice start that is interrupted right after its first attempt was stored frees its slot through the close.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `L102` (FR-001, FR-002) with `code/backend/tests/integration/test_live_first_attempt.py::test_a_first_attempt_that_is_stored_but_never_sent_frees_the_slot`; expected failure: the slot is still held after 30 seconds (`slot_not_released`) in both cases; fix task T002
  The new file follows `test_a_second_attempt_that_is_stored_but_never_sent_frees_the_slot`. Right after the write of the first attempt, one case cancels the start and the other ends the call. Each expects one release by the close, whose log event says false for `unconfirmed`, as for an unsent second attempt, no connection to the voice service (FR-003), and a new start of the same person that works (SC-001).
  In the same commit, add `test_an_unknown_first_write_frees_the_slot_once_the_store_is_back` for the edge case: the store fails during this write, with the attempt stored and not stored. It expects `upstream_unavailable`, no connection, and a free slot without the sweep once the store is back.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_live_first_attempt.py`. All four cases fail because the slot stays held.
- [X] T002 [US1] Fix `L102` (FR-001, FR-002, FR-003, FR-004) in `code/backend/src/caller_runtime/services/admission.py`; rerun `code/backend/tests/integration/test_live_first_attempt.py::test_a_first_attempt_that_is_stored_but_never_sent_frees_the_slot`
  Remove the branch for the first voice attempt from `begin_attempt` and update its docstring, as the plan describes. Don't change the tests of T001.
  Check: the command of T001 passes completely, and `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_admission.py tests/integration/test_live_second_attempt.py tests/integration/test_live_second_attempt_limits.py tests/integration/test_slot_release_failures.py` passes unchanged (SC-002). The voice endpoint tests take long, so Project checks run them with the rest of the backend tests. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. Project checks must be green
before merge.
