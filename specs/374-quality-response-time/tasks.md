# Tasks: Console v2 · Quality: response time and trend

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [quickstart.md](quickstart.md)

Merge `main` before the first task and before the last push. T003 needs `main` with #529. Each task is one
pushed commit. Write its tests first and see them fail. Results go to the ledger's history, not here.

## Phase 1: The numbers of a run (US1, US2)

**Goal**: A finished run keeps its pass rate, its response time and its number of voice turns.
**Independent test**: a stored run with calls that is scored.

- [X] T001 [US1] Calculate the waits of a call in the new `code/management/management_app/services/turn_waits.py` and the numbers of a run in the new `services/run_figures.py`, add the optional object to `models/evaluation_runs.py` (`data-model.md`, `Run.figures.passRate`, `Run.figures.responseMs` and `Run.figures.voiceTurns`), and store it in `services/judging.py` in the write that marks a finished Quality run as scored. (FR-002, FR-003, FR-007, FR-010)
  - Tests first in `code/management/tests/unit/test_run_figures.py`: one table for the turns that count (a pause in a turn, a caller who cuts in, an early answer, no answer, the greeting), and one for 0, 19 and 20 voice turns with the value calculated by hand. In `tests/unit/test_evaluation_models.py`: a run without the object keeps its form. In `tests/integration/test_judging.py`: a scored Quality run has its numbers, without calls that end as errors; a damaged part doesn't stop the scoring; other runs and cancelled runs get none; a run that is already scored keeps its numbers.
  - Check: `uv run --locked pytest tests/unit/test_run_figures.py tests/unit/test_evaluation_models.py tests/integration/test_judging.py` passes in `code/management`.

## Phase 2: The numbers for the page (US1, US2)

**Goal**: The overview of the Quality page has the numbers of both sides and the values of both lines.
**Independent test**: ten stored runs with known numbers, read by two people.

- [X] T002 [US2] Read the last eight values of each number in `code/management/management_app/adapters/evaluation_run_store.py`, carry the stored numbers in `services/run_reading.py`, and add the lines to the overview in `services/quality_runs.py`, with the time limit and the reuse of the plan. (FR-001, FR-005, FR-006, FR-007)
  - Tests first in `code/management/tests/integration/test_quality_runs.py`: the lines have the last eight values, oldest first, up to the shown run, and leave out runs without the number, cancelled runs and single cases; a draft of somebody else is in no line, and no draft is in the line of the live version; no conversation of another run is read; a storage error leaves out only the lines.
  - Check: `uv run --locked pytest tests/integration/test_quality_runs.py` passes in `code/management`.

## Phase 3: The page (US1, US2)

**Goal**: An editor sees the response time, the differences in words, and both lines.
**Independent test**: the browser journey of the Quality page.

- [ ] T003 [US1] Show the numbers, the differences, the lines, the explanation and the texts of the plan in `code/management/management_app/state/quality.py` and `components/quality.py`, with the parts that the Overview already has. Update `docs/management-frontend.md`, `docs/architecture.md` and, for an older image, `docs/runbooks/evaluation.md`. (FR-001, FR-003, FR-004, FR-005, FR-008, FR-009, FR-011, FR-012)
  - Tests first in `code/management/tests/unit/test_quality_state.py`: one table for faster, slower, the same, too few voice turns, no calls, not measured and nothing to compare with; a line only with two values. Extend the journey in `tests/browser/test_quality.py` with the explanation on focus, the text of the lines, both themes with axe, and 320 px.
  - Check: `uv run --locked pytest tests/unit/test_quality_state.py tests/browser/test_quality.py` passes in `code/management`.

## Order and coverage

Tasks run in order, because each uses the one before. The page is unchanged until T003.

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-005 | T002, T003 |
| FR-002, FR-010 | T001 |
| FR-003 | T001, T003 |
| FR-004, FR-008, FR-009, FR-011, FR-012 | T003 |
| FR-006 | T002 |
| FR-007 | T001, T002 |
