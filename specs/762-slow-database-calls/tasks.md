# Tasks: Calls and their sound stay on time when the database is slower

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here. "Quick check" means
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`.

## Phase 1: User Stories 1 and 3 - Sound on time, and an end when it must (P1)

**Goal**: Sound uses the newest confirmed state at once, and the changes of one copy run one after the other. A confirmed refusal still ends the call.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce the gap in FR-005 of `specs/709-slow-state-read` (here FR-001) with `code/backend/tests/integration/test_slower_database.py::test_sound_never_waits_during_constant_writes`; expected failure: a piece of sound waits about 0.1 seconds for a read; fix task T002
  Use the real admission service and a store that answers reads and writes 0.1 seconds later. One call writes all the time, and 60 pieces of sound arrive for another one. Expect that no piece waits for a read, for `check_media` and for `check_output`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_slower_database.py` fails for this reason only.
- [X] T002 [US1] Fix FR-005 of `specs/709-slow-state-read` (here FR-001 to FR-003 and FR-007 to FR-009) in `code/backend/src/caller_runtime/services/admission.py`; rerun `code/backend/tests/integration/test_slower_database.py::test_sound_never_waits_during_constant_writes`
  Follow *Design* in the plan, points 1 to 3. In `code/backend/tests/unit/test_admission.py` and `code/backend/tests/integration/test_slot_release_failures.py`, change the setup of the existing tests that the plan names, and only that or the waiting it names.
  Check: these three test files, `code/backend/tests/integration/test_slow_state_read.py` and `code/backend/tests/integration/test_slow_state_read_limits.py` (unchanged) and the quick check pass.
- [X] T003 [US3] Prove the limits (FR-001 to FR-003, FR-007, FR-009) in `code/backend/tests/unit/test_admission.py`
  State: an older read that answers after a newer write, and an older write that answers after a newer read, never replace the newer state, also with equal times and with a refusal in the newer one; a refusal that another copy has stored with an equal time stays known when an own write answers late. Sound: only one read runs at a time, a failed one is tried again after half a second, and the known state counts just under 5 seconds and no longer at 5 seconds. Refusal: a slot that is released, fenced, owned elsewhere or stopped ends the call with the check after the read that shows it. Changes: three at once start one after the other and read the store at most once; a conflict with another copy is repeated from a fresh read; waiting for the turn counts toward the limit and ends as `authority_unavailable`; a start that reads first takes a place that another copy has just freed; a sweep whose store hangs gives its turn back after its one limit. Correct T002's code if a test finds a fault.
  Check: the test file and the quick check pass.

## Phase 2: User Story 2 - Not taken for silent (P1)

**Goal**: The silence clock is written next to the conversation and never ends a call by mistake.

**Independent test**: The tests of T004.

- [X] T004 [US2] Write the silence clock next to the conversation (FR-004 to FR-006, FR-008) in `code/backend/src/caller_runtime/services/admission.py`
  Follow *Design* in the plan, point 4. Write the tests first, in `code/backend/tests/unit/test_admission.py`: storing it fails three times in a row while the caller speaks, the call goes on, and it ends as silent only after the full time from the last words; words every 0.125 seconds for 4 seconds lead to two writes, and no piece of words waits for one; a text message has the same rules; the closing starts after words that couldn't be stored, and its clock stays frozen; a refusal that the write finds ends the call with the next check; the limits of the call and of the sign-in still end a call whose caller speaks; words at the very moment the call starts are stored. In `code/backend/tests/integration/test_voice_session_end.py`, move the clock of the test that the plan names.
  Check: both test files, `code/backend/tests/contract/test_voice_endpoint.py`, `code/backend/tests/contract/test_text_endpoint.py` and the quick check pass.

## Phase 3: User Story 1 - Five calls (P1)

- [X] T005 [US1] Show that five calls hold (FR-001, FR-008, SC-001, SC-006) in `code/backend/tests/integration/test_slower_database.py`
  Hold five calls for 30 seconds with a store that is 0.1 seconds slower. Expect all five to hold, and 99 % of the sound in each direction to be at most 1 second late. If #753 is merged, start its capacity test for this instead of a second one. Then run it once by hand with the command of the quickstart, or the smaller test if #753 isn't merged, and expect at most 200 ms. Record the numbers, the computer and the added lines of product code in the ledger.
  Check: the test passes, `git diff --numstat origin/main...HEAD -- code/backend/src` shows at most 140 added lines, and the quick check passes.

## Phase 4: The maintained documents

- [X] T006 Describe the new rules (FR-010) in `docs/architecture.md`, `docs/conversation-endpoints.md` and `docs/runbooks/scaling.md`
  State that sound doesn't wait while a confirmed state under 5 seconds is known, when a refusal ends a call, that the silence clock is written at most every 2 seconds next to the conversation, that a failed write of it doesn't end the call, and that the changes of one copy run one after the other. Remove the wait of 0.3 seconds. Don't edit the directories of other features.
  Check: no page in `docs/` says that sound waits for the store for 0.3 seconds, and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes; it needs Chromium from `ci.py frontend`, otherwise Project checks runs it.

## Dependencies and execution order

T001 to T006 in this order, because they share files or describe the result.
T001 and T002 are pushed together. Project checks must be green before merge.

## Phase 5: A document that T006 missed

- [X] T007 Describe the new rule for storing the silence clock (FR-010) in `docs/capacity.md`
  The table of feature 008 says that the caller's speech leads to one write per turn. State that it is at most one write every 2 seconds for each call, and how many writes five callers add up to.
  Check: no page in `docs/` names another rate for these writes, and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes.
