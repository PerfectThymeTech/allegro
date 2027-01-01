# Tasks: An old ticket never blocks the next start of a test

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - The next start works (P1)

**Goal**: A start works, no matter how old the unused ticket of an earlier start is.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `one-end-to-end-admission-deadline` (FR-001) with `code/management/tests/contract/test_browser_tests.py::test_old_unused_ticket_never_blocks_the_next_start`; expected failure: the second start is closed with code 1008 instead of 1000 at each of the four ages; fix task T002
  Give the fixture `ticket_api` the optional parameter for the allowance for clock differences, as the plan describes; its default stays 0. The regression sets it to one second, leaves one ticket unused, moves the clocks to 8.9, 9.0, 9.5 and 9.99 seconds, issues a second ticket, connects, waits 0.3 seconds, signs in and expects the normal end with code 1000 (SC-001).
  In the same commit, add the other tests (SC-002). One covers scenarios 2 and 3 at 9.0, 9.5, 9.99 and 10.5 seconds: with only the old ticket the connection is refused before it opens; with a fresh one too, the old ticket is refused and the fresh one works (FR-003). One covers scenario 4 by reading the limit that the function sets (FR-002): unused tickets with 0.1 and 9 seconds left give 3 seconds, with 0.5 and 1 second left 1 second, and one in its last second with one that has 4.5 seconds left 3 seconds. One covers that a ticket of another session doesn't count (FR-002, FR-003): the same person signed in a second time, has no ticket in that session, and the connection is refused before it opens.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_browser_tests.py`. All four cases of the regression fail because the connection is closed with 1008. The other new tests fail for the same cause, except the case of 10.5 seconds and the test with another session, which pass already. Every existing test passes.
- [X] T002 [US1] Fix `one-end-to-end-admission-deadline` (FR-001, FR-002, FR-003) in `code/management/management_app/api/test_sessions.py`; rerun `code/management/tests/contract/test_browser_tests.py::test_old_unused_ticket_never_blocks_the_next_start`
  Calculate the time left in one place and take the longest time of the usable tickets, as the plan describes. Don't change the tests of T001.
  Check: the command of T001 passes completely. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. Project checks must be green
before merge.
