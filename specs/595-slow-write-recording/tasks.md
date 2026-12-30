# Tasks: One slow write no longer ends a recording

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not
here.

## Phase 1: User Story 1 - A short fault leaves the recording complete (P1)

**Goal**: A recording survives a short fault with all its sound, each part once.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce FR-001 with `code/backend/tests/integration/test_recording_failures.py::test_a_short_storage_fault_leaves_the_recording_complete`; expected failure: the recording ends with `recording.failed` instead of `recording.finished`; fix task T002
  Record a call through `RecordingPool` and `RecordingStore` with a synthetic append blob that stores bytes, checks the position of each append and refuses a second create. One table has the cases: an append without an answer that didn't arrive, an append answered with 503, an append that arrived without an answer, a create that arrived without an answer, and two faults with a successful write between them (SC-001). The call ends while the fault lasts. In each case the recording must be complete, and its sound must be the sound of the call, each part once and in order. Shorten the times of the store with `monkeypatch.setattr(..., raising=False)`, so that the test also runs before the fix.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_recording_failures.py -k short_storage_fault` fails in every case because the recording ends with `recording.failed`.
- [X] T002 [US1] [US2] Fix FR-001 in `code/backend/src/caller_runtime/adapters/recording_store.py` and `code/backend/src/caller_runtime/services/recording.py`; rerun `code/backend/tests/integration/test_recording_failures.py::test_a_short_storage_fault_leaves_the_recording_complete`
  Add the repeat to `_write` and raise the limits of the queue, as the plan describes (FR-001 to FR-007). In the same commit:
  - `code/backend/tests/integration/test_recording_failures.py`: with a lasting fault after the first window, the recording ends within the allowed time after the first failed attempt with the reason of the storage, and the stored part stays readable (SC-002); the live call goes on during repeated writes (FR-006, SC-003); a full queue ends at 6,144 frames or 3 MiB (SC-004).
  - `code/backend/tests/unit/test_recording_store.py`: the times are 2, 1 and 30 seconds; the answers that are repeated and the ones that end at once (403, 404); a refused position counts as arrived and the next append continues behind it; "already exists" is a collision only on the first attempt; a repeat that is cancelled keeps the reason of the storage (FR-003, FR-005, FR-007).
  - `docs/capacity.md`, `docs/architecture.md` and `docs/runbooks/recordings.md`: the new limits, and that the runtime repeats a write by itself while nobody may repeat one by hand (FR-009).

  Don't change the test of T001.
  Check: the T001 command passes, and so does `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_recording_failures.py tests/unit/test_recording_store.py tests/load/test_recording_capacity.py`. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.
- [X] T003 [US1] Log each survived fault as `recording.recovered` in `code/backend/src/caller_runtime/adapters/recording_store.py`, `code/backend/src/caller_runtime/composition.py` and `code/backend/src/caller_runtime/observability.py` (FR-008)
  In the same commit, test in `code/backend/tests/unit/test_recording_store.py` that one fault gives one line with its duration and reason, that a write without a fault gives none, and that a failing log doesn't end the recording. Test in `code/backend/tests/unit/test_recording_events.py` that the event accepts only its two reasons and hashes the ID. Describe the event in `docs/runbooks/monitoring.md`, and say that `caller.recording.store.duration` includes repeated attempts (FR-009).
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_recording_store.py tests/unit/test_recording_events.py tests/integration/test_recording_failures.py` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` pass before the push.

## Phase 2: Findings of the review

- [X] T004 [US1] [US2] Test the time limits and five recordings at once in `code/backend/tests/integration/test_recording_failures.py` and `code/backend/tests/load/test_recording_capacity.py` (FR-002, FR-007, SC-002 to SC-004)
  - After the call, with a clock that the test controls: a write that recovers between 13 and 15 seconds after the call gives a complete recording; one that doesn't is cancelled at 15 seconds. If a closing block could be written, the recording ends with it at 13 seconds, as today.
  - The 30 seconds, with the same clock: measured from the first failed attempt, the last attempt is cut at the deadline, and the part stored before stays intact.
  - Extend the five-slot scenario with one short fault through the real store: all five recordings are complete, the queues stay within the limit, and the delay of the sound stays within the tolerance of that scenario.

  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_recording_failures.py tests/load/test_recording_capacity.py` fails only in the case of the write that recovers late and in the one that is cancelled at 15 seconds.
- [X] T005 [US2] Let a write under way use the time up to 15 seconds after the call in `code/backend/src/caller_runtime/services/recording.py`, and correct `docs/capacity.md` (FR-004, FR-007, FR-009)
  In `docs/capacity.md`, name the memory with its objects, call the 122 writes logical writes, and say that repeated attempts come on top for requests, throttling and cost.
  Check: the command of T004 passes together with `tests/unit/test_recording_store.py`, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Dependencies and execution order

T004 and T005 follow T003. T005 needs the failing test of T004, and both are pushed together.

T001, T002, T003. T002 needs the failing test of T001, and both commits are pushed together.
T003 needs the repeat of T002. Project checks must be green before merge.
