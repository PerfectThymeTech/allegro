# Tasks: Console v2 · Quality: run everything and see if it passes

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the contract](contracts/quality-runs.md)

Each task is one pushed commit with its tests first. `main` is merged with #457 before T001, and again
before the last push. Models and runtime are stand-ins in all tests, and browser tests wait for what the
page shows, never for a time. Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: Foundation

- [ ] T001 Move what both pages need out of the Simulated callers page, without a change of behavior: the state to `code/management/management_app/state/run_view.py`, the components to `code/management/management_app/components/run_view.py` and the reading of a run to `code/management/management_app/services/run_reading.py`, as listed under "Shared parts" in [plan.md](plan.md). `code/management/management_app/state/caller_runs.py`, `code/management/management_app/components/caller_runs.py` and `code/management/management_app/services/caller_runs.py` keep only what is their own (FR-010, FR-011, FR-016)
  - The tests of #457 aren't changed. They prove that the page stays the same.
  - Check: `uv run --locked pytest tests/integration/test_caller_runs.py tests/unit/test_callers_state.py tests/unit/test_run_summary.py tests/browser/test_callers.py` ([quickstart.md](quickstart.md)) passes in `code/management`, and `git diff` shows no change under `code/management/tests`.
- [ ] T002 Let a permit for a text conversation name a run and a copy together, in `code/backend/src/caller_runtime/domain/conversation.py` and `code/management/management_app/models/test_session.py`, and describe it in `docs/conversation-endpoints.md`. The table "Start permit" in [the contract](contracts/quality-runs.md) has all combinations (FR-005, FR-006)
  - Tests first in `code/backend/tests/contract/test_permit_vector.py` and `code/management/tests/contract/test_permit_vector.py`: the new permit is the same on both sides, permits of today keep their exact bytes, and a voice permit with both is refused. In `code/backend/tests/contract/test_text_endpoint.py`: the conversation uses exactly the named content; missing, expired or different content refuses the turn and never uses the live version; a tool that the live version doesn't allow is refused; a client can't name a copy.
  - Check: `uv run --locked pytest tests/unit/test_admission.py tests/unit/test_record_origin.py tests/contract/test_permit_vector.py tests/contract/test_text_endpoint.py` ([quickstart.md](quickstart.md)) passes in `code/backend`, and `uv run --locked pytest tests/contract/test_permit_vector.py` in `code/management`.

## Phase 2: User Story 1 — Run everything (P1)

**Goal**: The server runs all cases and callers against my draft or the live version. **Independent test**: start a run on a draft with stand-ins, change the draft, and follow the run to its end.

- [ ] T003 [US1] Run a frozen draft in the engine and let only its owner read it: formats in `code/management/management_app/models/evaluation_runs.py`, the rule of one run at a time, the newest runs and the list in `code/management/management_app/adapters/evaluation_run_store.py`, the copy in `code/management/management_app/adapters/test_copies.py`, its named problems and its life in `code/management/management_app/services/test_revisions.py`, its use, its end and the owner rule in `code/management/management_app/services/evaluation_runs.py`, the same rule for the callers page in `code/management/management_app/services/run_reading.py` and `code/management/management_app/services/caller_runs.py`, the Conversations page without these conversations in `code/management/management_app/state/conversations.py`, the permit in `code/management/management_app/services/evaluation_talk.py`, the agents of a draft in `code/management/management_app/services/judging.py`, the start for the page in the new `code/management/management_app/services/quality_runs.py`, the wiring in `code/management/management_app/composition.py`, and the rules for copies of runs in `docs/security.md`. The rules of `Run.quality`, `Run.draft`, `Run.draft.fingerprint`, `Run.draft.expiresAt`, `Run.draft.agents`, `Run.revisionId`, `Run.revisionNumber`, `Run.reason`, `Run.startedBy`, `Frozen copy.ttl` and `Frozen copy.expiresAt` are in `data-model.md` (FR-001 to FR-010, FR-017, FR-019 to FR-021)
  - Tests first in the new `code/management/tests/integration/test_quality_runs.py`, for a run with cases and callers on a draft: every permit names the same copy while the draft changes and is discarded; a draft with problems is refused with their names, and like one without an audit record it starts and stores nothing; another person's draft can't be named; the copy is gone after a finish, a cancel, a stop, a restart and a deletion that failed once; a ticket, a publish and Test Lab refuse it, and nobody reads it after its end or after 24 hours; the run stops when less than 10 minutes are left; with an unreadable copy a conversation waits, a running one is an error, and the run stops when none can start; a new live version stops a run on the live version and not this one; agents and tools are still named when it is scored after its end.
  - In the same file, for who may do what: another editor and a tester get "not found" for the run, its answers, results and conversations, the cancel, the list and trying a judge, also when the services of the Judges and the Simulated callers page are asked with its number; a second run is refused in all combinations of the two pages, also when two start at once, and the Simulated callers page still shows its own latest run; datasets that aren't for the gate, archived ones and ones without a text case are left out; 200 conversations start and 201 don't; a changed total or target is refused; roles; known text is in no log, trace or audit record.
  - One conversation with a caller and one with a tool that both versions allow go through the content endpoint and the tool rule of the test host, so the copy is really read.
  - `code/management/tests/unit/test_conversations_state.py`: a record of a run on a draft is left out, also by its ID and when it is all of a page, and a test of a draft in Test Lab stays.
  - `code/management/tests/integration/test_live_composition.py`: without the setting there is no service, and without drafts it offers the live version only. Stored runs and copies of today keep their exact form in `code/management/tests/integration/test_evaluation_runs.py` and `code/management/tests/integration/test_test_copies.py`.
  - Check: `uv run --locked pytest tests/integration/test_quality_runs.py tests/integration/test_evaluation_runs.py tests/integration/test_caller_runs.py tests/integration/test_judging.py tests/integration/test_test_copies.py tests/integration/test_live_composition.py tests/unit/test_conversations_state.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 3: User Stories 2 to 4 — See the result, find out why, cancel (P1, P2)

**Goal**: The page answers whether the draft passes. **Independent test**: finish a run with one failed case and one failed caller, read the banner and open both; cancel another run.

The three stories share one banner and one state, so they are built together.

- [ ] T004 [US2] Add the page: the result for the target in `code/management/management_app/services/quality_runs.py`, how many cases and callers passed in `code/management/management_app/services/run_summary.py`, the state in the new `code/management/management_app/state/quality.py`, the banner, cards, list and dialogs in the new `code/management/management_app/components/quality.py` and `code/management/management_app/pages/quality.py`, the entry in `code/management/management_app/page_registry.py`, which of the two pages has the open run in `code/management/management_app/services/caller_runs.py` and `code/management/management_app/components/caller_runs.py`, the page in `docs/management-frontend.md`, and the diagram of the plan under "Evaluation Module" in `docs/architecture.md` with a link to it (FR-001, FR-003, FR-004, FR-006, FR-008, FR-010 to FR-019, FR-021, FR-022, FR-024)
  - Tests first in `code/management/tests/unit/test_run_summary.py`: rows for the passed and ended cases and callers.
  - Tests first in `code/management/tests/integration/test_quality_runs.py`, one row for each line of the table "What the banner says" in [plan.md](plan.md); also a draft that is changed and changed back, a draft that is published or discarded, an older run of an earlier draft, and what another editor and a tester see while and after a run on a draft.
  - Tests first in the new `code/management/tests/browser/test_quality.py`: the one keyboard journey of [quickstart.md](quickstart.md) in both themes, with a cancel after the question; axe finds nothing, and nothing overlaps at 1440 and 320 px. A failed read offers **Try again**, and without the setting the page says that it isn't set up here. Existing tests that list the pages of v2 get the new page.
  - Check: `uv run --locked pytest tests/unit/test_run_summary.py tests/integration/test_quality_runs.py tests/integration/test_caller_runs.py tests/browser/test_quality.py tests/browser/test_callers.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 4: Proof

- [ ] T005 Add the new tests to `docs/testing.md`, merge `main`, and run all checks and the tests of [quickstart.md](quickstart.md) (FR-020, FR-021, FR-024)
  - Search `code/infra` and `.github` for `CALLER_EVALUATION_STORAGE`. Expected: no environment sets it.
  - Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` (`docs/testing.md`) passes from the repository root, and so do the tests in [quickstart.md](quickstart.md).

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-003, FR-004, FR-008, FR-017, FR-019, SC-001, SC-004 | T003, T004 |
| FR-002, FR-007, FR-009, SC-002 | T003 |
| FR-005 | T002, T003 |
| FR-006 | T002, T003, T004 |
| FR-010 | T001, T003, T004 |
| FR-011, FR-016, SC-003 | T001, T004 |
| FR-012 to FR-015, FR-018, FR-022, SC-005, SC-007 | T004 |
| FR-020, SC-006 | T003, T005 |
| FR-021 | T003, T004, T005 |
| FR-024 | T004, T005 |

Tasks run in order. T001 and T002 don't touch the same files, but each task is still pushed alone. T003
needs T002, and T004 needs T001 and T003. After T003 everything works on the server without a page; T004
makes it usable, and only both together are worth a release.
