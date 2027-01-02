# Tasks: A short silence before the handover is no gap

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the
ledger, not here.

## Phase 1: User Story 1 - A complete request is answered at once (P1)

**Goal**: Complete words reach the agent without the mark and without a wait.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `delegation-handling` (FR-001, FR-002) with `code/backend/tests/integration/test_voice_transcript_gap.py::test_a_short_silence_before_the_handover_is_no_gap`; expected failure: in both cases the agent gets "The order number is twelve. [rest not transcribed]" instead of the plain words; fix task T002
  The new file uses the helpers of `test_voice_delegation_context.py`. The last word ends 0.7 seconds before the handover. One case has no configured wait, as in `int`, the other 2 seconds. Each expects the plain words; the second also expects that the runtime doesn't wait (SC-001).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_voice_transcript_gap.py`. Both cases fail because of the mark.

## Phase 2: User Stories 1 and 2 - The rule, the log and the documents (P1, P2)

**Goal**: One rule decides the wait, the mark and the log, and the documents describe it.

**Independent test**: The regression passes, and the log event names the gap.

- [X] T002 [US1] [US2] Fix `delegation-handling` (FR-001 to FR-006) in `code/backend/src/caller_runtime/services/conversation.py`, `code/backend/src/caller_runtime/services/delegation.py` and `code/backend/src/caller_runtime/observability.py`; rerun `code/backend/tests/integration/test_voice_transcript_gap.py::test_a_short_silence_before_the_handover_is_no_gap`
  Implement the rule, the gap and the log field as the plan and `contracts/delegation-log-event.md` describe. Don't change the file of T001.
  In `code/backend/tests/integration/test_voice_delegation_context.py`, add one table of cases for the mark, the wait, `untranscribed` and the gap in the log: a gap of 1.5 seconds, just above it and 2 seconds (SC-002), a last word after the handover, and a request without words after a handled one (FR-004). There and in `code/backend/tests/integration/test_conversation.py`, move the times of every test that expects the mark or a wait so that its gap is above the limit, without changing what it expects. This includes the test of words that arrive during the wait (scenario 3 of user story 1). In `code/backend/tests/unit/test_observability.py`, cover the new field with a safe value and with refused ones.
  Update `docs/conversation-endpoints.md`, `docs/runbooks/monitoring.md` with the query P4, `docs/environments.md` and `docs/capacity.md` as the plan lists (FR-006).
  Check: the command of T001 passes, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_voice_delegation_context.py tests/integration/test_conversation.py tests/unit/test_observability.py`. In a new environment, `uv run --project code/tools --locked python code/tools/scripts/ci.py frontend` prepares the browser of the docs check. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` pass before the push.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. Project checks must be green
before merge. SC-003 is checked in `int` after the rollout, as the plan says.
