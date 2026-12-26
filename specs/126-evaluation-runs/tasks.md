# Tasks: Run many test conversations by themselves

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the permit contract](contracts/text-start-permit.md)

Each task is one pushed commit with its tests first. The commands run in `code/management` unless a
task says otherwise. Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: User Story 1 — Start and read runs (P1)

- [ ] T001 [US1] Add the formats, states and limits in `code/management/management_app/models/evaluation_runs.py` and the store in `code/management/management_app/adapters/evaluation_run_store.py`, and allow `evaluation-records` in `code/management/management_app/adapters/azure_clients.py` (FR-001, FR-002, FR-014)
  - Tests first in `code/management/tests/integration/test_evaluation_runs.py`, with `code/management/tests/evaluation_double.py` extended: two starts at the same time get different numbers, a failed start leaves nothing, a change with an old ETag is read again, an audit record is written once. `code/management/tests/unit/test_azure_clients.py` now expects the container to be allowed.
  - Check: `uv run --locked pytest tests/integration/test_evaluation_runs.py tests/unit/test_azure_clients.py` passes.
- [ ] T002 [US1] Add estimate, start, cancel and the reads with their roles in `code/management/management_app/services/evaluation_runs.py` (FR-001, FR-002, FR-008 to FR-013, FR-017, FR-019)
  - Tests first in `code/management/tests/integration/test_evaluation_runs.py`: one item per case with the exact versions and the live revision; every refusal leaves the store unchanged and names the dataset version where one is at fault; the seventh run and item 201 are refused; an estimate stores nothing; an editor, a tester and a person with neither role; a tester sees the starter's name but no ID; cancelling a waiting run; a stopped or ended one stays as it is.
  - Check: `uv run --locked pytest tests/integration/test_evaluation_runs.py` passes.

## Phase 2: User Story 2 — Run the conversations, with cancel and recovery (P1)

- [ ] T003 [US2] Move sending one turn and checking its events into a module function in `code/management/management_app/adapters/text_relay.py`, used by `TextRelay` (FR-004)
  - The Test page must not change, so its existing tests stay as they are.
  - Check: `uv run --locked pytest tests/unit/test_backend_connection.py` passes without an edit to that file.
- [ ] T004 [US2] Add the background task with its three workers in `code/management/management_app/services/evaluation_runs.py` (FR-003 to FR-008, FR-013, FR-014, FR-018)
  - Tests first in `code/management/tests/integration/test_evaluation_runs.py` with a fake runtime and a fake clock: never more than three running in a run of 200 items; turns in order and answers stored before the next turn; a full runtime at the greeting and at a later turn; 60 minutes without a start; a break after the first event is not repeated; 10 minutes; a restart; a cancel during a turn and during a pause; a new revision between turns and after the last one; storage that fails for an answer and for the run itself, counted in the existing metric; counts that add up; no content in logs or audit records.
  - Check: `uv run --locked pytest tests/integration/test_evaluation_runs.py` passes.

## Phase 3: User Story 5 — Origin and wiring (P1)

This phase starts when #182 is on `main` and `main` is merged into this branch.

- [ ] T005 [US5] Add the optional `origin` to the text start permit in `code/management/management_app/models/test_session.py` and `code/backend/src/caller_runtime/domain/conversation.py`, set it in `code/management/management_app/services/evaluation_runs.py`, and pass it from the verified permit to the conversation record in `code/backend/src/caller_runtime/services/admission.py` and `code/backend/src/caller_runtime/services/conversation_policy.py` (FR-016)
  - Tests first in `code/contracts/permit_vector.py`, both `tests/contract/test_permit_vector.py` and `code/backend/tests/integration/test_record_origins.py`: today's permits stay byte for byte the same; another value, `null` and a voice permit with the field are refused; a run's conversation gets `quality_run` and every other one `console_test`. Update `docs/conversation-endpoints.md` in the same commit.
  - Check: `uv run --locked pytest tests/contract/test_permit_vector.py tests/integration/test_evaluation_runs.py` passes in `code/management`, and `uv run --locked pytest tests/contract/test_permit_vector.py tests/integration/test_record_origins.py` passes in `code/backend`.
- [ ] T006 [US5] Build the store in `code/management/management_app/live.py`, start and stop the background task in `code/management/management_app/composition.py`, and update `docs/architecture.md`, with the engine in its evaluation diagram, and `docs/configuration-guide.md` (FR-015)
  - Tests first in `code/management/tests/integration/test_live_composition.py` and `code/management/tests/contract/test_entrypoint.py`: without the setting no container is opened, no task starts and the fingerprint is unchanged; with it the task starts and stops with the app; an invalid setting stops the start.
  - Check: `uv run --locked pytest tests/integration/test_live_composition.py tests/contract/test_entrypoint.py` passes, then `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes from the repository root.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-002 | T001, T002 |
| FR-003, FR-005, FR-006, FR-007, FR-018, SC-001, SC-002, SC-003, SC-004 | T004 |
| FR-004 | T003, T004 |
| FR-008, FR-013 | T002, T004 |
| FR-009, FR-010, FR-011, FR-012, FR-017, FR-019, SC-005 | T002 |
| FR-014 | T001, T004 |
| FR-015, SC-006 | T006 |
| FR-016 | T005 |

User stories 3 and 4 have no phase of their own: T002 and T004 cover them. Tasks run in order. T004
needs T003, and T006 needs all others.
