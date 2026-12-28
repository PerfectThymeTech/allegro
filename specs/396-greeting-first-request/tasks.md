# Tasks: A request during the greeting is answered

**Input**: [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md) and [quickstart](quickstart.md)

Run the check commands from `code/backend` unless a task says otherwise. Record
observed results in the ledger, not here. `L42` in T001 and T002 is the greeting
rule of the feature 006 voice contract that the spec cites; `FR-###` are this
spec's requirements.

## Phase 1: User Story 1 - Speak during the greeting and get an answer (P1)

**Goal**: The caller's request waits for the greeting's request and is answered.

**Independent test**: The table of T001.

- [X] T001 [US1] Reproduce `L42` with `code/backend/tests/contract/test_voice_endpoint.py::test_a_request_during_the_greeting_waits_for_its_place`; expected failure: scenarios 1 and 2 end at once with `work_busy` and the failure line; fix task T002
  Add one parametrized test with a row for each of the spec's four scenarios (FR-001 to FR-005, SC-001). Rows 1 and 2 use `hold_greeting()`; row 3 holds the greeting before its request is sent; row 4 lets it finish. Row 1 shortens the remark timetable as `test_voice_wait_feedback.py` does and checks a remark, then the answer, and that the model gets the caller's request only after the release. Row 2 shortens the work budget in the test only and checks one failure line, the code `work_deadline_exceeded`, no request of the caller at the model and a call that still works. Rows 1 to 3 check that the greeting is never spoken. Use events to force the order, not sleeps.
  Check: `uv run --locked python -m pytest -q tests/contract/test_voice_endpoint.py -k request_during_the_greeting` fails in rows 1 and 2 for the stated reason, not in setup; rows 3 and 4 pass. `uv run --locked ruff check .` and `uv run --locked ruff format --check .` pass.
- [X] T002 [US1] Fix `L42` in `code/backend/src/caller_runtime/services/conversation.py`; rerun `code/backend/tests/contract/test_voice_endpoint.py::test_a_request_during_the_greeting_waits_for_its_place`
  Add the greeting's event to `code/backend/src/caller_runtime/adapters/foundry_text.py` and the wait before the first model request in `_execute`, for voice sessions only, as the plan describes (FR-001 to FR-004). Don't change `admission.py`, `api/voice.py` or the greeting (FR-005). Correct the docstring of `wait_for_failed_greeting`, which says that a delegation is refused.
  Check: the T001 command passes in all rows. Then the second command in quickstart.md passes with no existing assertion changed (SC-002). `uv run --locked ruff check .`, `uv run --locked ruff format --check .` and `uv run --locked mypy` pass.
- [X] T003 [US1] Describe the wait in `docs/conversation-endpoints.md` (greeting and waits), and in `docs/runbooks/scaling.md` and `docs/runbooks/monitoring.md` when `work_busy` still occurs (FR-001, FR-002, FR-005).
  Check: read each changed sentence against the plan; none promises that a sent request is cancelled.

## Phase 2: Verification

- [ ] T004 Run the full backend tests and the repository check (FR-005, SC-002).
  Check: `uv run --locked python -m pytest -q` passes, and from the repository root `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes. Project checks must be green before merge.

## Dependencies and execution order

T001 must fail for the stated reason before T002 starts. T003 follows T002, then
T004. No task runs in parallel.
