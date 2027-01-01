# Tasks: A refused voice start gets a second attempt

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. "Quick check" means
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`.

## Phase 1: User Story 1 - A refused start still becomes a call (P1)

**Goal**: One refusal or broken connection no longer ends a call before it begins.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `phase-aware-deadline-policy` (FR-001) with `code/backend/tests/integration/test_live_second_attempt.py::test_a_call_begins_after_one_refusal_and_ends_as_normal`; expected failure: the call gets an error with `upstream_unavailable` instead of `ready`; fix task T002
  Use the composed runtime with a voice service that answers the first start with an `error` event with the code `model_not_deployed` and accepts the second. Expect `ready`, two connections, a normal end after a stop, and no failure entry in the log (FR-007).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_live_second_attempt.py` fails for this reason only.
- [X] T002 [US1] Fix `phase-aware-deadline-policy` (FR-001 to FR-005, FR-007 to FR-009) in `code/backend/src/caller_runtime/adapters/gpt_live.py`, `code/backend/src/caller_runtime/services/admission.py` and `code/backend/src/caller_runtime/adapters/admission_repository.py`; rerun `code/backend/tests/integration/test_live_second_attempt.py::test_a_call_begins_after_one_refusal_and_ends_as_normal`
  Follow *Design* in the plan. The store accepts the one write only under the rule in data-model.md for `ResourceProgress.attempted`, `ResourceProgress.settled`, `ResourceProgress.settlement_ref` and `ResourceProgress.attempt`.
  In the same commit, add to the test file: a table with every "yes" case of the plan, which begins at the second attempt; a table with the refused sign-ins and the invalid, too large or changed answers, which get one attempt; two refusals, which give the error of today, free the slot and let the same person start again; the pause of one second; and the voice of a simulated caller. Change the two tests in `code/backend/tests/unit/test_admission.py` that SC-004 means so that they expect two connections, and keep their other assertions.
  Check: the command of T001, `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_admission.py tests/integration/test_slot_release_failures.py` and the quick check pass.

## Phase 2: User Story 2 - No second attempt where it could do harm (P1)

**Goal**: The limits hold also around the pause and in the store.

**Independent test**: The tests of T003.

- [X] T003 [US2] Prove the remaining limits (FR-002, FR-003, FR-004, FR-009) in `code/backend/tests/integration/test_live_second_attempt.py` and `code/backend/tests/unit/test_admission.py`
  There is one attempt if the pause doesn't fit in the time left, the first connection can't be closed, the runtime already knows at the end of the pause that the call has ended, the start is cancelled during the pause, the second attempt can't be recorded, or the runtime can't record the begun session. A start that is cancelled during the second attempt closes its connection and frees the slot. If the result of the second write is unknown, nothing is sent and the slot is freed. A second attempt without an answer ends at the limit of the one start, ten seconds after it began. A call whose connection breaks after it began opens no other connection. The store refuses the one write for a model attempt, a third voice attempt, an attempt with a session, an ended call and another open attempt than the named one. Correct T002's code if a test finds a fault.
  Check: both test files and the quick check pass. Then load a stored call on its second attempt with the code of `origin/main`, in a scratch directory outside the repository; it is read without an error (FR-009).

## Phase 3: User Story 3 - Operators see unreliable voice models (P2)

**Goal**: The log names each start that needed the second attempt.

**Independent test**: The tests of T004.

- [X] T004 [US3] Write `test.live.second_attempt` (FR-005, FR-006, FR-007) from `code/backend/src/caller_runtime/adapters/gpt_live.py` and `code/backend/src/caller_runtime/observability.py` as in contracts/second-attempt-event.md, and explain it in `docs/runbooks/monitoring.md`
  Write the tests first, in `code/backend/tests/integration/test_live_second_attempt.py` and `code/backend/tests/unit/test_observability.py`: one entry with the outcome and the first failure's class and code after a start that worked and one that failed; the second failure in `test.live.failure` if both fail; the first failure there, and no new entry, without a second attempt; no new entry for a start that worked at once; no text of the service in any entry; and the outcome `success` refused for every other diagnostic event.
  In the runbook, add the row and correct the number of events and the sentences that say that each event names a failed session and has the outcome `failure`.
  Check: both test files and the quick check pass, and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes; it needs Chromium from `ci.py frontend`, otherwise Project checks runs it.

## Dependencies and execution order

T001, T002, T003 and T004 in this order, because they share files. T001 and T002 are pushed
together. Project checks must be green before merge.

## Phase 4: Convergence

- [X] T005 CRITICAL: correct `docs/runbooks/scaling.md`, which still says that a voice session makes exactly one Live attempt, per Constitution III (contradicts)
  Say that the start of a voice session makes one Live attempt, or two if the first one fails before the session begins, and link the entry `test.live.second_attempt` in `docs/runbooks/monitoring.md`. The slot still holds one Live closure to settle at the end.
  Check: no page in `docs/` states for today's behavior that there is only one attempt, and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes; it needs Chromium from `ci.py frontend`, otherwise Project checks runs it.
