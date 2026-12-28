# Tasks: Console v2 · Quality: run a single case

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [quickstart.md](quickstart.md)

Each task is one pushed commit with its tests first. `main` is merged before T001, and again before the last
push. Models and runtime are stand-ins in all tests, and browser tests wait for what the page shows, never for
a time. Each check below also includes
`uv run --project code/tools --locked python code/tools/scripts/ci.py check` from the repository root
(`docs/testing.md`), which passes, because CI runs it on every push. Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: User Story 3 — Keep the Quality result and drafts safe (P1), the run on the server

**Goal**: The server runs one case on the own draft or the live version, and nobody else's result changes. **Independent test**: finish a Quality run, run one of its cases alone with the opposite result, and compare the answer of the Quality page.

- [X] T001 [US3] Build the single run on the server: the mark `Run.purpose` with the rules of [data-model.md](data-model.md) in `code/management/management_app/models/evaluation_runs.py`; its queries and the refusal of a second open single run in `code/management/management_app/adapters/evaluation_run_store.py`; the purpose and the one case at the start in `code/management/management_app/services/evaluation_runs.py`; the target, the check and the frozen copy moved from `code/management/management_app/services/quality_runs.py` to the new `code/management/management_app/services/run_target.py`; the new `code/management/management_app/services/single_runs.py` with the calls and refusals of [plan.md](plan.md); and its wiring in `code/management/management_app/composition.py` (FR-002 to FR-009, FR-011 to FR-016)
  - The existing tests of the Quality page, the Simulated callers page and the engine keep their assertions. The new queries go into `code/management/tests/evaluation_double.py`.
  - Tests first in the new `code/management/tests/integration/test_single_runs.py`:
    - The whole answer of the Quality page and of the Simulated callers page is the same before and after a single run with the opposite result, on a draft and on the live version. A Quality run can start while a single run waits.
    - A run on the draft and one on the live version: one item, the right content, and the copy is deleted at the end. A run stored with `quality: true` is still a Quality run.
    - Refused: a second single run, also with two starts at the same time; a newer or archived dataset, a voice case, a changed draft and a new live version, each with its own cause; a draft with problems. No refused start leaves a copy.
    - Another editor and a tester can't start, read or cancel, and get the same "not found" for a run on a draft as for a number that doesn't exist. A single run can't be read as a Quality run, and the other way round.
    - One table for the answer: passed, failed, no verdict, a failed conversation, a judge without a result, a missing score, a stop and a cancel.
    - Without the evaluation setting the app has no service for single runs (in `code/management/tests/integration/test_live_composition.py`).
    - Known text of a draft, a conversation and a reason is in no log, trace or audit record.
  - Check: `uv run --locked pytest tests/integration/test_single_runs.py tests/integration/test_quality_runs.py tests/integration/test_evaluation_runs.py tests/integration/test_caller_runs.py tests/integration/test_live_composition.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 2: User Stories 1 and 2 — Check a fix, compare with the live version (P1, P2)

**Goal**: An editor runs a case from its row and reads the answer. **Independent test**: run one case on the draft and on the live version with the keyboard and read the dialog.

The choice of the target is part of the dialog, so both stories are built together.

- [ ] T002 [US1] Build the button and the dialog: the reading of any conversation and the end of late answers in `code/management/management_app/state/run_view.py`; the new `code/management/management_app/state/single_run.py`; two optional places in `conversation_dialog` in `code/management/management_app/components/run_view.py`; the button, the choice and the answer with the states and refusals of [data-model.md](data-model.md) in the new `code/management/management_app/components/single_run.py`; the button in the case row in `code/management/management_app/pages/datasets.py`; and the state of the Datasets page in `code/management/management_app/page_registry.py` (FR-001, FR-002, FR-005 to FR-011, FR-013, FR-016, FR-017)
  - Tests first in the new `code/management/tests/unit/test_single_run_state.py`: the button is there for an editor and a text case, and not for a tester, an audio case, an older version, an archived dataset or without the evaluation setting; the draft is chosen each time the dialog opens, and the choice stays after an error; an answer and a refusal for another case are dropped; each cause of a refusal has its own sentence, and the dialog then shows the target of now; an error or a missing score is never shown as passed or failed; a draft that has changed since the last result is named; a closed dialog doesn't read again.
  - Tests first in `code/management/tests/browser/test_datasets.py`, with a made-up service in `code/management/tests/editor_app.py`: the one keyboard journey of [quickstart.md](quickstart.md) in both themes; axe finds nothing, and nothing overlaps at 1440 and 320 px.
  - Check: `uv run --locked pytest tests/unit/test_single_run_state.py tests/unit/test_datasets_state.py tests/browser/test_datasets.py tests/browser/test_quality.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 3: Documentation and proof

- [ ] T003 Describe the single run and how it differs from a Quality run in `docs/architecture.md`, the button and the dialog in `docs/management-frontend.md`, the owner rule and what is stored in `docs/security.md`, and the new tests in `docs/testing.md`. Merge `main`, and run all checks and the tests of [quickstart.md](quickstart.md) (FR-015, FR-018)
  - Search `code/infra` and `.github` for `CALLER_EVALUATION_STORAGE`, and compare with `main`. Expected: no environment sets it, and this change touches neither folder.
  - Check: the tests in [quickstart.md](quickstart.md) pass.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-010, FR-017, SC-001, SC-006 | T002 |
| FR-002, FR-005 to FR-009, FR-011, FR-013, FR-016, SC-003 | T001, T002 |
| FR-003, FR-004, FR-012, FR-014, SC-002, SC-004 | T001 |
| FR-015, SC-005 | T001, T003 |
| FR-018 | T003 |

Tasks run in order, and none runs beside another: T002 needs the service of T001, and T003 describes both.
After T001 nothing is visible yet. After T002 the feature is complete.
