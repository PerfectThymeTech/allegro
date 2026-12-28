# Tasks: A small clock correction doesn't end a test session

**Input**: [spec](spec.md), [plan](plan.md) and [data model](data-model.md)

Run the commands from the repository root; `ci.py` stands for
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. Record
observed results in the ledger, not here. In the first lines, `L50-L54` is the
restored part of feature 002's conversation contract.

## Phase 1: User Story 1 - Keep the test session after a small clock correction (P1)

**Goal**: A small backward step of the system clock doesn't refuse or end a test
session. User Story 2, the close code and reason in the test output, is part of
T001, so that its failure already explains itself.

**Independent test**: The end-to-end test of T001.

- [X] T001 [US1] Reproduce `L50-L54` with `code/e2e/tests/test_live_journey.py::test_a_small_clock_step_keeps_the_test_session`; expected failure: after a small step on the management application's clock, the connection is refused with 1008 `test_permission_denied`; fix task T002
  Test: step either application's clock, or both, back by 20 and 900 ms, before the connection and during the session (SC-001, scenarios 1 and 2). Open all connections in that file through one helper that names the close code and reason of a refusal, and cover it with a 1500 ms step (FR-004, SC-002, scenario 3). Run the test and log the failure before changing the runtime; the cases that step only the runtime's clock then fail as the table in the spec says.
  Runtime: add `SteadyClock` in `code/backend/src/caller_runtime/clock.py` by the rules in `data-model.md` for `SteadyClock.skew`, `SteadyClock.now`, `SteadyClock.tick` and `SteadyClock.highest`. Use it in `code/backend/src/caller_runtime/composition.py`. Shorten the deadline in `code/backend/src/caller_runtime/services/admission.py` by `data-model.md` `AdmissionWindow.deadline` (FR-001 to FR-003). Add the log entry in `code/backend/src/caller_runtime/observability.py` by `data-model.md` `ClockRefusal.event`, `ClockRefusal.error_code` and `ClockRefusal.mode` (FR-005), and its row in `docs/runbooks/monitoring.md`.
  Unit tests: `code/backend/tests/unit/test_clock.py` covers every rule of `SteadyClock`, the edge cases of the spec, scenarios 3 and 4, and exactly one or no log entry (SC-004); `code/backend/tests/unit/test_admission.py` covers the deadline, and that admission refuses an elapsed-time clock that goes back, which passes before the fix too (SC-001, scenario 4).
  Check: `ci.py check` and `ci.py quick` pass. In `ci.py e2e`, only the cases that step the management application's clock still fail.
- [ ] T002 [US1] Fix `L50-L54` in `code/management/management_app/composition.py`; rerun `code/e2e/tests/test_live_journey.py::test_a_small_clock_step_keeps_the_test_session`
  Management application: add `SteadyClock` in `code/management/management_app/clock.py` by the rules in `data-model.md` for `SteadyClock.skew`, `SteadyClock.now`, `SteadyClock.tick` and `SteadyClock.highest` (FR-001 to FR-003). Add the log entry in `code/management/management_app/observability.py` by `data-model.md` `ClockRefusal.event`, `ClockRefusal.error_code` and `ClockRefusal.mode` (FR-005). Give the one clock to every reader that the plan names.
  Unit tests: `code/management/tests/unit/test_clock.py` covers the same cases as in T001, and that a step while a ticket is issued leaves the ticket valid. `code/management/tests/unit/test_test_console.py` covers that the connection is refused when the elapsed-time clock goes back, which passes before the fix too (SC-001, scenario 4).
  Documentation: extend the row in `docs/runbooks/monitoring.md` with this application, and explain the tolerance in `docs/configuration-guide.md`.
  Check: `ci.py check`, `ci.py quick` and `ci.py e2e` pass (SC-001 to SC-004).

## Dependencies and execution order

T002 follows T001. The end-to-end check stays red between the two pushes and
must be green, like all Project checks, before merge.
