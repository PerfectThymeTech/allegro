# Tasks: Console v2 · Simulated callers: try one text conversation

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the contract](contracts/caller-turn-endpoint.md)

Each task is one pushed commit with its tests first. `main` is merged before T001 and before the last
push. Commands run in the directory that the task names. Model and runtime are stand-ins in all tests,
and browser tests wait for what the page shows. Results go into the ledger history (`gates.py log`),
never into this file.

## Phase 1: User Stories 1 to 3 — Try, end and read a conversation (P1)

The three stories share one engine and one panel, so they are built together.

- [X] T001 [US1] Add the caller-turn endpoint to the runtime: format, fixed rules and check of the answer in `code/backend/src/caller_runtime/domain/caller_turn.py`, the protection it shares with judges in `code/backend/src/caller_runtime/api/judge.py`, `code/backend/src/caller_runtime/services/judging.py` and `code/backend/src/caller_runtime/adapters/identity.py`, the origin in `code/backend/src/caller_runtime/domain/conversation.py` and, because both apps read the same signed examples, in `code/management/management_app/models/test_session.py`, wiring in `code/backend/src/caller_runtime/composition.py`, the path in `code/backend/src/caller_runtime/metrics.py` and `code/backend/tests/contract/test_route_inventory.py`, the signed examples in `code/contracts/judge_vector.py` and `code/contracts/permit_vector.py`, and the endpoint and origin in `docs/conversation-endpoints.md` (FR-005, FR-006, FR-007, FR-015, FR-017, FR-018, FR-021)
  - Tests first in `code/backend/tests/unit/test_caller_turn.py`: orders in an agent's answer stay inside the data, also with quotes and line breaks; an unknown next step, an empty or too long message is unusable.
  - Tests first in `code/backend/tests/contract/test_caller_turn_endpoint.py`: no sign-in and a missing, expired, reused or foreign permit are refused before anything is read, also a permit for judges here and the other way round; the model request has no tools and isn't stored; two requests run already, no free slot and a 429 give the busy answer; no content in logs. The shared examples prove that the permits for tests and dataset runs stay the same, and `tests/integration/test_record_origins.py` that a conversation is recorded as `simulated_caller`.
  - Check: `uv run --locked pytest tests/unit/test_caller_turn.py tests/contract/test_caller_turn_endpoint.py tests/contract/test_judge_endpoint.py tests/contract/test_judge_vector.py tests/contract/test_permit_vector.py tests/contract/test_route_inventory.py tests/integration/test_record_origins.py` passes in `code/backend`, and `uv run --locked pytest tests/contract/test_permit_vector.py tests/contract/test_judge_vector.py` in `code/management`.
- [X] T002 [US1] Run a try in the engine of the management app: move the shared turn, permit and places from `code/management/management_app/services/evaluation_runs.py` to `code/management/management_app/services/evaluation_talk.py`, add `code/management/management_app/services/caller_conversation.py` and `code/management/management_app/services/caller_tries.py`, the formats in `code/management/management_app/models/evaluation_runs.py`, storage in `code/management/management_app/adapters/evaluation_run_store.py`, permit and request in `code/management/management_app/adapters/judge_client.py`, the shared model places in `code/management/management_app/services/judging.py`, and build the service in `code/management/management_app/composition.py` only with the evaluation setting (FR-001 to FR-011, FR-013 to FR-019)
  - Tests first in `code/management/tests/integration/test_caller_tries.py` with a fake clock: each ending once, also when two happen together, and no message after it, also when another instance stored the ending; the limit of turns and of minutes, and a goal reached after the last turn wins; ending during a slow answer; no free place and a full runtime, after which the conversation before is still the last one; two starts at once; a restart, an unexpected error in the task, and a try that no task holds after its minutes; a new live version in between; an unsaved, archived or voice caller, or one whose version changed before the click; a caller saved during its conversation keeps its version; an unusable message; the agents before and after a handover in one answer; start, end and read by role; no text in logs or audit records.
  - Tests first in `code/management/tests/integration/test_evaluation_runs.py`: a try and a dataset run never use more than three places together, stored dataset runs keep their form, and the number of a try isn't found as a dataset run. In `code/management/tests/integration/test_live_composition.py`: without the setting there is no container, task or permit. In `code/management/tests/contract/test_judge_vector.py`: the signed permit equals the shared example.
  - Check: `uv run --locked pytest tests/integration/test_caller_tries.py tests/integration/test_evaluation_runs.py tests/integration/test_judging.py tests/integration/test_live_composition.py tests/contract/test_judge_vector.py tests/contract/test_permit_vector.py` passes in `code/management`.
- [X] T003 [US1] Add the panel in `code/management/management_app/components/caller_try.py` with its state in `code/management/management_app/state/caller_try.py`, place it with small edits in `code/management/management_app/pages/callers.py` and `code/management/management_app/state/callers.py`, and describe it in `docs/management-frontend.md` instead of the note that no caller can be started (FR-001, FR-002, FR-004, FR-009 to FR-014, FR-019 to FR-021)
  - Tests first in `code/management/tests/unit/test_callers_state.py`: an answer that arrives after another caller was chosen isn't shown; unsaved changes and a voice caller give their reason; without the setting there is no panel.
  - Tests first in `code/management/tests/browser/test_callers.py`: one journey with the keyboard in both themes, in which an editor starts a caller, reads messages as they appear, reloads while it runs and sees it go on, ends it, reloads and finds it as the last one, and a tester reads it without buttons; new messages arrive in the polite log; axe finds nothing, and nothing overlaps at 1440 and 320 px.
  - Check: `uv run --locked pytest tests/unit/test_callers_state.py tests/browser/test_callers.py` passes in `code/management`.

## Phase 2: Documentation and proof

- [X] T004 Describe a try with its diagram, limits, model calls and storage in `docs/architecture.md`, link it from `docs/management-frontend.md` and `docs/conversation-endpoints.md`, add the new tests to `docs/testing.md`, merge `main` and run all checks (FR-016, FR-019, FR-021)
  - Search `code/infra` and `.github` for `CALLER_EVALUATION_STORAGE`. Expected: no environment sets it.
  - Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes from the repository root, and so do the tests in [quickstart.md](quickstart.md).

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-002, FR-004 | T002, T003 |
| FR-003, FR-008, SC-003 | T002 |
| FR-005, FR-006, FR-007 | T001, T002 |
| FR-009, FR-010, FR-011, SC-002, SC-004 | T002, T003 |
| FR-012, FR-020, SC-001 | T003 |
| FR-013, FR-014, SC-006 | T002, T003 |
| FR-015, FR-017, FR-018, SC-005 | T001, T002 |
| FR-016 | T002, T004 |
| FR-019 | T002, T003, T004 |
| FR-021 | T001, T003, T004 |

Tasks run in order.
