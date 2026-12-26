# Tasks: A stopped voice call always ends as stopped

**Input**: [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md) and [quickstart](quickstart.md)

Run the check commands from `code/backend` unless a task says otherwise. Record
observed results in the ledger, not here.

## Phase 1: User Story 1 - Stop a call without a false error (P1)

**Goal**: The caller's handled stop decides the result, and real failures are
still reported.

**Independent test**: The regression of T001.

- [ ] T001 [US1] Reproduce `server-control-messages` with `code/backend/tests/integration/test_voice_session_end.py::test_a_stop_decides_the_end_when_another_task_finishes_with_it`; expected failure: the last message is `error` or `ended` with `time_limit` instead of `ended` with `stopped`; fix task T002
  Add one test with two cases that finish exactly when the stop fences the call: the voice service relay fails with `live_unavailable`, and the service's goodbye finishes with `time_limit` (FR-001; SC-001). Assert the last message, and that no `test.session.failure` or `test.slot` event is recorded (FR-002). Use events, not sleeps, to force the order.
  Check: `uv run --locked python -m pytest -q tests/integration/test_voice_session_end.py -k stop_decides` must fail in both cases for the stated reason, not in setup. `uv run --locked ruff check .` and `uv run --locked ruff format --check .` pass.
- [ ] T002 [US1] Fix `server-control-messages` in `code/backend/src/caller_runtime/api/voice.py`; rerun `code/backend/tests/integration/test_voice_session_end.py::test_a_stop_decides_the_end_when_another_task_finishes_with_it`
  After `asyncio.wait`, let a reader that finished without an error decide `stopped` before the goodbye and the other finished tasks are read (FR-001, FR-002). Keep the order of every other case (FR-003). Add no retry, wait or change to `gpt_live.py`.
  Check: the T001 command passes in both cases. Then `uv run --locked python -m pytest -q tests/integration tests/contract/test_voice_endpoint.py tests/unit/test_voice_task_order.py` passes with no existing test changed (SC-003). `uv run --locked ruff check .`, `uv run --locked ruff format --check .` and `uv run --locked mypy` pass.
- [ ] T003 [US1] State in `docs/conversation-endpoints.md`, where the `ended` codes are explained, that a handled stop always gives `stopped`, even if something else ends or fails at the same moment (FR-001).
  Check: read the paragraph against the plan's result order; it adds no other promise.

## Phase 2: Verification

- [ ] T004 Run the loaded loop in `specs/329-voice-stop-race/quickstart.md`, step 3 (SC-002).
  Check: it prints `passed 50 of 50`, and `tests/integration/test_voice_wait_feedback.py` is unchanged on the branch.
- [ ] T005 Run the full backend tests and the repository check (FR-003, SC-003).
  Check: `uv run --locked python -m pytest -q` passes, and from the repository root `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes. Project checks must be green before merge.

## Dependencies and execution order

T001 must fail for the stated reason before T002 starts. T003 follows T002, then
T004 and T005. No task runs in parallel.
