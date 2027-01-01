# Tasks: The voice service no longer asks for "let me check"

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
"Quick check" means `uv run --project code/tools --locked python code/tools/scripts/ci.py check`.
"New tests" means
`uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_acknowledgement_delay.py`.

## Phase 1: User Story 1 - The answer comes without an announcement (P1)

**Goal**: Every voice start asks for the wait of 0.8 seconds, and a refusal of it never stops a
call. Both come in one commit, because the setting alone could stop every call.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `specs/674-varied-first-words/spec.md#FR-002` with `code/backend/tests/integration/test_acknowledgement_delay.py::test_a_voice_start_asks_for_the_wait`; expected failure: the delegation in the start request has only a type and no `acknowledgement_delay_ms`; fix task T002
  Use the composed runtime and the fixtures of `code/backend/tests/integration/test_live_second_attempt.py`. Expect the value 800 in the first request of a real call, and a call that begins.
  Check: New tests fail for this reason only.
- [ ] T002 [US1] Fix `specs/674-varied-first-words/spec.md#FR-002` (FR-001 to FR-006, FR-008 and FR-009 of this spec) in `code/backend/src/caller_runtime/adapters/gpt_live.py` and `code/backend/src/caller_runtime/composition.py`; rerun `code/backend/tests/integration/test_acknowledgement_delay.py::test_a_voice_start_asks_for_the_wait`
  Follow *Design* in the plan, except for the log. What the replica remembers is `AcknowledgementDelay.refused` and `AcknowledgementDelay.accepted` in data-model.md.
  In the same commit, add one table to the new test file with the five answers of SC-002: confirmed, left out, confirmed with another time, refused by name, and refused without a name. For each, the call begins, and the table says what each attempt and the first attempt of the next call ask for. Change the two existing tests that the plan names, and keep their other assertions.
  Also in the same commit, update `docs/conversation-endpoints.md` (the setting, when a start leaves it out, and that the quiet note cancels the acknowledgement) and `docs/configuration-guide.md` (with the switch off, the acknowledgement comes after 0.8 seconds).
  Check: New tests, `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_admission.py tests/contract/test_gpt_live.py tests/integration/test_live_second_attempt.py tests/integration/test_live_second_attempt_limits.py`, `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_wait_feedback.py tests/unit/test_conversation.py tests/contract/test_voice_endpoint.py -k "quiet or wait"` (the quiet note and the remarks are as before) and the quick check pass. `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes too; it needs Chromium from `ci.py frontend`, otherwise Project checks runs it.

## Phase 2: User Story 2 - Calls begin even if the service doesn't know the setting (P1)

**Goal**: The remaining cases of the spec are proven.

**Independent test**: The tests of T003.

- [ ] T003 [US2] Prove the remaining cases (FR-003 to FR-006, FR-008, FR-010) in `code/backend/tests/integration/test_acknowledgement_delay.py`
  Another reason: another named part, each known code in both spellings, an unknown code, and a connection that breaks. Before the first acceptance, the second attempt goes without the setting, and the next call asks for it again. After it, both attempts ask for it. A refusal in a form that isn't recognized counts as another reason, so the call begins.
  A refusal counts as caused by the setting if only the text names it, or if it comes with the code of a refused sign-in. It also turns the setting off after an earlier acceptance, if too little time is left for a second attempt, and if the second attempt fails. Two starts that are refused at the same time each begin at their second attempt. A new runtime asks for the setting again. The voice of a simulated caller follows the same rules and shares what the replica remembers.
  A time that the service reports unasked is accepted. An answer with another voice, model or text still ends the start after one attempt. Correct T002's code if a test finds a fault.
  Check: New tests and the quick check pass.

## Phase 3: User Story 3 - Operators see that the setting is refused (P2)

**Goal**: The log says with a fixed code that the setting was refused or not confirmed.

**Independent test**: The tests of T004.

- [ ] T004 [US3] Write `test.live.acknowledgement_delay` (FR-007) from `code/backend/src/caller_runtime/adapters/gpt_live.py` and `code/backend/src/caller_runtime/observability.py` as in contracts/acknowledgement-delay.md, and explain it in `docs/runbooks/monitoring.md`
  Write the tests first, in `code/backend/tests/integration/test_acknowledgement_delay.py` and `code/backend/tests/unit/test_observability.py`: `refused` after a refusal by name and without a name; `unconfirmed` if the setting is left out or confirmed with another time; no entry if it is confirmed, if the start fails for another reason, or if the start didn't ask for it; no text of the service in any entry; and `test.live.second_attempt` and `test.live.failure` as before.
  In the runbook, add the row, correct the number of events and the sentence about what they name, and explain the two cases without an entry: a second attempt for every call, and calls that fail until the replica is restarted.
  Check: New tests, `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_observability.py` and the quick check pass. `verify_docs.py` passes as in T002.

## Dependencies and execution order

T001, T002, T003 and T004 in this order, because they share files. T001 and T002 are pushed
together. Project checks must be green before the merge.

## After the merge

The maintainer deploys to `int` and follows
[quickstart.md](quickstart.md#after-the-deployment-to-int) for SC-004 and SC-005. This is due
before a release beyond `int`, not before the merge.
