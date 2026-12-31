# Tasks: No long pause after the first sentence of an answer

**Input**: [spec](spec.md), [plan](plan.md) and the [log contract](contracts/turn-log-fields.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
`<py>` stands for `uv run --directory code/backend --no-sync python -m pytest -q`, and `<ci> check` for
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`. Each task is one pushed
commit with its tests and documents.

## Phase 1: User Stories 1 and 2 - An answer without a gap (P1)

**Goal**: The rest follows the first spoken word at once, without waiting for the confirmation, and
an answer starts and stops as today.

**Independent test**: The regression of T001 and the existing tests of early answers.

- [X] T001 [US1] Reproduce `specs/587-answer-sooner-voice/spec.md#FR-005` with `code/backend/tests/integration/test_early_answer.py::test_the_rest_does_not_wait_for_the_confirmation`; expected failure: the voice hasn't got the finished rest within one second of its first word, because the rest waits for the confirmation; fix task T002
  The answer is finished before the first word, and the limit of 2 seconds is raised to 30 so that only the confirmation can end the wait. Two cases: the confirmation comes only after the rest, and it never comes. Both expect no rest before the first word, then the rest within one second, every part once and in order, and nothing left behind from the confirmations (FR-001, FR-002, FR-005, FR-007, SC-001).
  Check: `<py> tests/integration/test_early_answer.py -k does_not_wait_for_the_confirmation` fails only because the rest is missing. The other tests of the file pass, and `<ci> check` passes. This failure is the only one allowed until T002.
- [X] T002 [US1] Fix `specs/587-answer-sooner-voice/spec.md#FR-005` in `code/backend/src/caller_runtime/services/conversation.py`; rerun `code/backend/tests/integration/test_early_answer.py::test_the_rest_does_not_wait_for_the_confirmation`
  In `_give`, wait for the confirmation only between the pieces of one text, not before the first piece of the rest, and correct its description (plan, part 1). In the same commit, let a gap in GPT-Live's words count as the begin of the rest only after the end of a sentence (plan, part 3). Adapt the two tests that the plan names in `code/backend/tests/integration/test_early_answer.py` and `code/backend/tests/unit/test_conversation.py`; each keeps what it proves. Add one case in `code/backend/tests/unit/test_conversation.py`: after a first sentence, a rest over 500 bytes still sends its later pieces one by one after each confirmation (FR-003, FR-005). Add a table in `test_early_answer.py`: the voice takes a breath inside the first sentence after it got the rest, and an "okay" makes it drop the rest; with a quick and with a late confirmation the rest is given once more (FR-005, FR-006). Describe the new rule in `docs/conversation-endpoints.md` under "The first sentence at once", "Spoken parts" and "A rest that nobody heard".
  Check: the T001 command passes, and so does `<py> tests/integration/test_early_answer.py tests/integration/test_answer_delivery.py tests/unit/test_conversation.py` (FR-004, FR-006, SC-004). `<ci> check` and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` pass.

## Phase 2: User Story 3 - The cause is visible (P2)

**Goal**: The log says how long the finished rest waited, and its pause is the silence before the rest.

**Independent test**: The log lines of a scripted call with a breath inside the first sentence.

- [ ] T003 [US3] Log `rest_wait_seconds` and keep the longest silence as `pause_seconds` in `code/backend/src/caller_runtime/services/turn_timing.py`, `code/backend/src/caller_runtime/services/conversation.py` and `code/backend/src/caller_runtime/observability.py` (FR-008, FR-009)
  First add tests that fail before the change. In `code/backend/tests/unit/test_turn_timing.py`, one table: a breath of 0.3 seconds inside the first sentence and 1.5 seconds of silence after it, with the rest given early or late, and its words noticed before or after its sound; the pause is 1.5 each time (SC-005). Also there: the wait of the rest, its first value after a second attempt, and no value without a rest. In `code/backend/tests/integration/test_early_answer.py`: a scripted call logs both values, also when the rest is heard only at the second attempt, and a breath inside the first sentence doesn't end the measurement. In `code/backend/tests/unit/test_observability.py`: the new field is allowed and holds only a number. Then change the code as in parts 4 and 5 of the plan, and adapt the two tests in `test_turn_timing.py` that the plan names. Describe both fields and how to read a long pause in `docs/runbooks/monitoring.md`, and add the new field to its query.
  Check: `<py> tests/unit/test_turn_timing.py tests/unit/test_observability.py tests/integration/test_turn_timing.py tests/integration/test_early_answer.py` passes. `<ci> check` and `verify_docs.py` pass as in T002.

## Dependencies

T001, then T002, then T003. T002 and T003 share `conversation.py` and `test_early_answer.py`, so
nothing runs in parallel.

## After the merge

The recorded run of [quickstart.md](quickstart.md) follows the next deployment (SC-002, SC-003). It is
not a task of this pull request: @marvinbuss starts it (Q3).
