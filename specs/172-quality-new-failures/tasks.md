# Tasks: Console v2 · Quality: what got worse in your draft

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [quickstart.md](quickstart.md)

Each task is one pushed commit with its tests first. Before T001, `main` is merged, or the branch of #471 if it
isn't on `main` yet; `main` is merged again before the last push. Models and runtime are stand-ins in all tests, and
browser tests wait for what the page shows, never for a time. Each check below also includes
`uv run --project code/tools --locked python code/tools/scripts/ci.py check` from the repository root
(`docs/testing.md`), which passes. Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: User Story 1 — See what my change broke (P1), the comparison on the server

**Goal**: The answer of the Quality service says for each failed conversation of a draft whether it is new. **Independent test**: finish a run of the draft and one of the live version with stand-ins, and read the labels from the service.

- [X] T001 [US1] Build the comparison on the server: the judge's ID and version of a failure in `code/management/management_app/services/run_summary.py`; `compare` and the live side with the rules of [data-model.md](data-model.md) in the new `code/management/management_app/services/quality_comparison.py`; the query for the newest finished Quality run of a revision in `code/management/management_app/adapters/evaluation_run_store.py`; the comparison in the answer, its limit of 5 seconds and what is kept between two readings in `code/management/management_app/services/quality_runs.py`; and the whole previous answer for the next reading in `code/management/management_app/state/run_view.py` and `code/management/management_app/state/quality.py` (FR-001 to FR-003, FR-006, FR-007, FR-012 to FR-014)
  - Tests first in the new `code/management/tests/unit/test_quality_comparison.py`: one table with every line of the label rules in [data-model.md](data-model.md), for a case and for a caller, also when two judges failed the conversation.
  - Tests first in `code/management/tests/integration/test_quality_runs.py`, with the new query in `code/management/tests/evaluation_double.py`:
    - The live run is missing, damaged, not scored or cancelled, with an older finished one behind the cancelled one. The draft's own result is the same in all of them.
    - The draft is still being scored: the failures found so far have labels. A live run that doesn't answer in time doesn't hold up the page.
    - A finished live run is read once for two readings of the page, and again after another version went live. Known text of a conversation, an expected outcome and a reason is in no log.
  - Extend `test_a_single_run_never_changes_what_the_other_pages_show` in `code/management/tests/integration/test_single_runs.py` with two assertions: the result of the dataset and the result of the live version are the same before and after a single run.
  - Check: `uv run --locked pytest tests/unit/test_quality_comparison.py tests/unit/test_run_summary.py tests/integration/test_quality_runs.py tests/integration/test_single_runs.py tests/integration/test_quality_gate.py` passes in `code/management`.

## Phase 2: User Story 2 — Get the comparison (P2), the choice

**Goal**: An editor with a draft sees and tests the live version on the same page. **Independent test**: with a draft, choose the live version, run everything on it and go back to the draft.

- [ ] T002 [US2] Build the choice between draft and live version: the wish, both targets and the check at the start in `code/management/management_app/services/quality_runs.py`, without the unused part of `code/management/management_app/services/run_target.py`; the control moved from `code/management/management_app/components/single_run.py` to `code/management/management_app/components/run_view.py`; the names of the choices shared by `code/management/management_app/state/quality.py` and `code/management/management_app/state/single_run.py`; and the choice above the run button in `code/management/management_app/components/quality.py` (FR-007, FR-008, FR-013, FR-015)
  - Tests first in `code/management/tests/integration/test_quality_runs.py`: an editor with a draft starts on the live version, which makes no copy, and the draft is then compared with that run; a draft that has changed or is gone and a new live version are a conflict at the start, and nothing starts; a tester gets the live version whatever the wish is.
  - Tests first in the new `code/management/tests/unit/test_quality_state.py`: the page starts with the draft each time it opens; a late answer for the earlier choice is dropped; after a failed reading the choice goes back; there is no choice without a draft or while a run goes on.
  - Check: `uv run --locked pytest tests/integration/test_quality_runs.py tests/unit/test_quality_state.py tests/unit/test_single_run_state.py tests/browser/test_quality.py tests/browser/test_datasets.py` passes in `code/management`.

## Phase 3: User Stories 1 and 3 — Read the labels and understand one failure (P1, P2)

**Goal**: The page shows labels, order, live numbers and the sentence, and the dialog shows what was expected with a link. **Independent test**: open the page with both runs, read the list and open one failure of each kind.

- [ ] T003 [US1] Show the comparison: the labels and their order in `failure_rows` in `code/management/management_app/state/run_view.py`; the live numbers and the sentence in `code/management/management_app/state/quality.py`; the label in the row in `code/management/management_app/components/run_view.py`; what was expected and the IDs for the links in `code/management/management_app/services/run_reading.py`; and the numbers, the sentence, the expected outcome and the link in `code/management/management_app/components/quality.py` (FR-004 to FR-007, FR-009 to FR-011, FR-015)
  - Tests first in `code/management/tests/unit/test_quality_state.py`: failures of all three kinds and more than three of them, in the short and in the full list; without labels the rows are today's; the sentence for a missing and for an unscored live run, and none without a failure or on the live version; the live numbers wait for the draft's.
  - Tests first in `code/management/tests/integration/test_quality_runs.py`: a conversation of a case has the expected outcome of the tested version of its dataset, also after the dataset changed, and one of a caller has the caller's ID.
  - Tests first in `code/management/tests/browser/test_quality.py`, with the live side in `MadeUpQuality` in `code/management/tests/editor_app.py`: the one keyboard journey of [quickstart.md](quickstart.md) with the choice, a label and the link, light at 1440 px and dark at 320 px; axe finds nothing, and nothing overlaps.
  - Check: `uv run --locked pytest tests/unit/test_quality_state.py tests/integration/test_quality_runs.py tests/integration/test_caller_runs.py tests/browser/test_quality.py tests/browser/test_callers.py tests/browser/test_datasets.py` passes in `code/management`.

## Phase 4: Documentation and proof

- [ ] T004 Describe the choice, the labels, their order and the dialog in `docs/management-frontend.md`, what is compared and when the live run is read in `docs/architecture.md`, and the new tests in `docs/testing.md`. Merge `main`, and run all checks and the tests of [quickstart.md](quickstart.md) (FR-013, FR-016)
  - Search `code/infra` and `.github` for `CALLER_EVALUATION_STORAGE`, and compare with `main`. Expected: no environment sets it, and this change touches neither folder.
  - Check: the tests in [quickstart.md](quickstart.md) pass.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001 to FR-003, FR-012, FR-014, SC-002, SC-003 | T001 |
| FR-004, FR-005, FR-009 to FR-011, SC-001, SC-005 | T003 |
| FR-006, SC-004 | T001, T003 |
| FR-007 | T001, T002, T003 |
| FR-008, SC-006 | T002 |
| FR-013 | T001, T002, T004 |
| FR-015 | T002, T003 |
| FR-016 | T004 |

Tasks run in order, and none runs beside another: T002 and T003 need the answer of T001, and T003 shows the labels
beside the choice of T002. After T001 nothing is visible yet.
