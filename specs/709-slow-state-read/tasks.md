# Tasks: One slow read of the stored state doesn't end a running call

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. "Quick check" means
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`.

## Phase 1: User Stories 1 and 2 - Hear the whole answer, end when it must (P1)

**Goal**: One slow or failed check no longer ends a running call. A refusal and 5 seconds without a successful check do.

**Independent test**: The regression of T001.

- [ ] T001 [US1] Reproduce `service-boundary-and-admission` (FR-001) with `code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer`; expected failure: the call ends with `upstream_unavailable` before all pieces of sound have arrived; fix task T002
  Use the real endpoints and a store that disturbs only reads. Four cases: a voice call and a simulated caller, each with one slow and one failed check while 20 pieces of sound arrive. Expect all 20 and a normal end after a stop.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_slow_state_read.py` fails for this reason only.
- [ ] T002 [US1] Fix `service-boundary-and-admission` (FR-001 to FR-006) in `code/backend/src/caller_runtime/services/admission.py`, `code/backend/src/caller_runtime/adapters/admission_repository.py` and `code/backend/src/caller_runtime/adapters/workload_identity.py`; rerun `code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer`
  Follow *Design* in the plan, points 1 to 4. Change the setup of the four existing tests that the plan names.
- [ ] T003 [US2] Prove the limits (FR-002 to FR-006) in `code/backend/tests/integration/test_slow_state_read.py` and `code/backend/tests/unit/test_admission.py`
  Calls: no successful check ends the call as `authority_unavailable` 5 to 6.5 seconds after the last one and frees its slot; after a slow check, a released slot, a fenced slot and a changed identity each end the call with the next answer, and the end of its time ends it without one; the sound goes on while the store gives no answer for 3 seconds; its read gets 0.3 seconds, and the last confirmed state counts just under 5 seconds and no longer at 5 seconds, also after it was used; a call that the runtime has stopped is refused without a read; one failed check leaves the answer of a text conversation complete; one missing answer of the sign-in service doesn't end the call. The service: one failed read in the work of an agent is repeated and the work goes on, the repeats end after 5 seconds even if the work has more time, a start isn't repeated, and a late answer of an older own write doesn't replace a newer state. Correct T002's code if a test finds a fault.
  Check: the files of T002 and T003, `tests/integration/test_slot_release_failures.py`, `tests/contract/test_voice_endpoint.py` and `tests/contract/test_text_endpoint.py` in `code/backend`, and the quick check pass.

## Phase 2: User Story 3 - See the cause in the log (P2)

**Goal**: The log names why a check was repeated or a call ended.

**Independent test**: The tests of T004.

- [ ] T004 [US3] Write `test.check` (FR-007, FR-008) from `code/backend/src/caller_runtime/services/admission.py`, `code/backend/src/caller_runtime/composition.py` and `code/backend/src/caller_runtime/observability.py` as in contracts/check-event.md
  Write the tests first, in `code/backend/tests/integration/test_slow_state_read.py` and `code/backend/tests/unit/test_observability.py`: a slow check, a failed check and a silent sign-in service each have exactly one line `recovered` with the right cause, duration and correlation ID; a disturbance that ends the call has one line `ended`, also while sound is running and if the call is stopped or fenced during its first bad check; no entry contains the text of the store's error; an unknown cause is refused.
  Check: both test files and the quick check pass.

## Phase 3: The maintained documents

- [ ] T005 Describe the new rule (FR-009) in `docs/architecture.md`, `docs/conversation-endpoints.md`, `docs/runbooks/monitoring.md` and `docs/runbooks/scaling.md`
  State the 5 seconds, that a confirmed refusal ends the call at once, that the sign-in service counts too, the limits for text conversations, and how to read `test.check`. Don't edit the directories of other features.
  Check: no page in `docs/` says that one check without an answer ends a running call or that its end comes within one second, and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes; it needs Chromium from `ci.py frontend`, otherwise Project checks runs it.

## Dependencies and execution order

T001 to T005 in this order, because they share files or describe the result.
T001 and T002 are pushed together. Project checks must be green before merge.
