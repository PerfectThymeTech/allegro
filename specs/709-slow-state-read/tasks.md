# Tasks: One slow read of the stored state doesn't end a running call

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. "Quick check" means
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`.

## Phase 1: User Story 1 - Hear the whole answer (P1)

**Goal**: One slow or failed check no longer ends a running call, and 5 seconds without one do.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `service-boundary-and-admission` (FR-001) with `code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer`; expected failure: the call ends with `upstream_unavailable` before all pieces of sound have arrived; fix task T002
  Use the real endpoints and a store that disturbs only the reads of checks. Four cases: a voice call and a simulated caller, each with one slow and one failed check while 20 pieces of sound arrive. Expect all 20, no wait of 0.5 seconds or more for a piece (FR-005), and a normal end after a stop.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_slow_state_read.py` fails for this reason only.
- [X] T002 [US1] Fix `service-boundary-and-admission` (FR-001 to FR-006) in `code/backend/src/caller_runtime/services/admission.py`, `code/backend/src/caller_runtime/adapters/admission_repository.py`, `code/backend/src/caller_runtime/adapters/workload_identity.py`, `code/backend/src/caller_runtime/services/conversation.py`, `code/backend/src/caller_runtime/services/text_conversation.py`, `code/backend/src/caller_runtime/adapters/gpt_live.py`, `code/backend/src/caller_runtime/adapters/capability_client.py` and `code/backend/src/caller_runtime/adapters/foundry_text.py`; rerun `code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer`
  Follow *Design* in the plan and contracts/running-call-check.md. The repeat already knows its cause and duration; T004 writes them to the log.
  In the same commit, add to the test file: a text conversation whose answer arrives completely, with the slow or failed read at each of the first reads after the start, and one with an answer that is still being written when the slow check has used up its limit; and a call without a successful check, as one table for voice, text and the simulated caller, which ends as `authority_unavailable` 5 to 6 seconds after the first bad check began and frees its slot. Two more cases in text conversations with a silent model while a check is repeated: the call ends after the same 5 to 6 seconds, and at once after a stop. One in which the 5 seconds end while an agent works, in voice and in text: the reason is `authority_unavailable`, `test.slot` says `state_store`, and another failure of the agent keeps its message. Change `test_authority_watcher_callback_cannot_block_rechecks_indefinitely` in `code/backend/tests/unit/test_admission.py` to the new limit, and make the outage in `test_a_store_outage_ends_the_test_and_the_sweep_releases_its_slot_afterwards` in `code/backend/tests/integration/test_slot_release_failures.py` longer than the 5 seconds, with its assertions unchanged. Where another existing test fakes the checks, give its stand-in the new call and keep its assertions. If an assertion has to change for another reason, log why.
  Check: the command of T001, `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_admission.py tests/unit/test_conversation.py tests/integration/test_slot_release_failures.py tests/contract/test_voice_endpoint.py tests/contract/test_text_endpoint.py` and the quick check pass.

## Phase 2: User Story 2 - End at once when the call may not go on (P1)

**Goal**: The new patience keeps no call alive that must stop.

**Independent test**: The tests of T003.

- [X] T003 [US2] Prove the limits (FR-002, FR-003, FR-005, FR-006) in `code/backend/tests/unit/test_admission.py` and `code/backend/tests/integration/test_slow_state_read.py`
  After one slow check, one table with each refusal ends the call with the next answer and its own reason: slot released, fenced or with another owner; identity changed, wrong or expired. In a text conversation with a silent model, a released or fenced slot does the same while the check is repeated. A stop and the end of the time end it while the store still gives no answer. The sign-in service gives no answer: a short outage is survived, a long one ends the call after 5 seconds, also if the store answers. A second disturbance has its own 5 seconds. A given-up call stays ended if the store answers again. The check before a tool and before a model request, as one table: with a state less than half a second old and no repeat it makes no read (SC-005); with an older one it waits for one shared read, and a read that takes 0.6 seconds is enough without another one; during a repeat it waits for a check that succeeds, even if the state is fresh; a repeat of another call doesn't matter. In a healthy call, the state of the once-per-second check and of an own write counts as fresh too, so the other checks need no read of their own, and while an own write takes long, a read that began during it is used again until the write ends (FR-006). An agent whose time is over first ends with its own limit. A slow or failed check before the call has begun ends the start as today. Overlapping reads, as one table: a slot that was released, fenced or taken over ends the call also if this answer arrives after the one of a read that began later; a read that began before the call was running doesn't end it; a read from before an interruption that answers after it doesn't let the interrupted answer through, also if the answer of the interruption's write was lost; and two own writes of different calls whose answers arrive in the wrong order both count. A check that began before the repeat and succeeds ends it, but a read without the identity doesn't where the identity is checked. A call that the runtime stopped is refused without a read, and failed work in a stopped call keeps its own reason. An interruption during a disturbance drops the parts of the answer that weren't sent yet. Correct T002's code if a test finds a fault.
  Check: both test files and the quick check pass.

## Phase 3: User Story 3 - See the cause in the log (P2)

**Goal**: The log names why a check was repeated or a call ended.

**Independent test**: The tests of T004.

- [X] T004 [US3] Write `test.check` (FR-007, FR-008, FR-009) from `code/backend/src/caller_runtime/services/admission.py`, `code/backend/src/caller_runtime/composition.py` and `code/backend/src/caller_runtime/observability.py` as in contracts/check-event.md, and explain it in `docs/runbooks/monitoring.md`
  Write the tests first, in `code/backend/tests/integration/test_slow_state_read.py` and `code/backend/tests/unit/test_observability.py`: each call of T001, T002 and T003 with a bad check that used up its limit or failed has exactly one line with the right outcome, reason, cause and duration, and the correlation ID of its other entries; the cause is the last one if they alternate; no answer from the sign-in service has its own cause; a call that is stopped during a disturbance has one line `stopped`, also with its own ID and also if it stops before the repeat has taken its first step; two calls that share one failed read have one line each, with their own ID and trace; no line for a start or a check within its limit; no text of the store in any entry; and an unknown cause is refused.
  Check: both test files and the quick check pass, and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes; it needs Chromium from `ci.py frontend`, otherwise Project checks runs it.

## Phase 4: The maintained documents

- [X] T005 Describe the new rule (FR-010) in `docs/architecture.md`, `docs/runbooks/scaling.md` and, where they mention the check or its end, `docs/conversation-endpoints.md` and `docs/security.md`
  State the 5 seconds, that a confirmed refusal ends the call at once, and that the sign-in service counts too. In the runbook for scaling, correct the row about a store that is briefly unavailable and the row about a store that isn't available, and link `test.check` in `docs/runbooks/monitoring.md`. Don't edit the directories of other features.
  Check: no page in `docs/` says that one check without an answer ends a running call or that its end comes within one second, and the command for the documents of T004 passes.

## Dependencies and execution order

T001, T002, T003, T004 and T005 in this order, because they share files or describe the result.
T001 and T002 are pushed together. Project checks must be green before merge.
