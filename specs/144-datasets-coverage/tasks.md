# Tasks: Console v2 · Datasets: coverage

Full commands are in [quickstart](quickstart.md). Write the tests first within
each task. Record observations with `gates.py log` or in the pull request,
never here. Merge `main` before T001 and before the last push. Browser tests
wait for what the page shows, never for a fixed time.

## Phase 1: US1 — see where test material is thin (P1)

Independent test: store datasets of all three sources and open the page as a tester.

- [X] T001 [US1] Read and count the scenarios (FR-001, FR-002, FR-004 to FR-007, FR-010). First extend `code/management/tests/unit/test_datasets_state.py`, and answer the new query in `code/management/tests/evaluation_double.py`: only the latest versions count; archived datasets and those for judges are left out; the source filter changes nothing; adding and removing a case changes the numbers; two spellings are one row under the most common one, or the first alphabetically if tied; the sentence is right without gaps, with three and with more than three per source; with 51 scenarios the 50 with the most gaps remain; without cases nothing is queried; after a failed dataset list there is no card; a failed read, or one with a listed version missing, is an error that can be retried; during a slow or failed read the source filter and opening a dataset keep working; a late answer never replaces a newer one or appears after the role ended; 100 datasets cost one query more than the list; the query selects no case text and no scenario is logged. Then add the read with `CaseScenarios.item_id`, `CaseScenarios.version` and `CaseScenarios.scenarios` as [data-model.md](data-model.md#read) defines them to `adapters/evaluation_store.py` and `services/evaluation.py`, add `state/datasets_coverage.py` with the [counting](data-model.md#counting), [sentence](data-model.md#sentence) and [states](data-model.md#card-states), and start the read from `state/datasets.py`, all in `code/management/management_app/`.
  Check: the quickstart unit tests and `ci.py quick` pass.
- [X] T002 [US1] Show the card (FR-001, FR-003 to FR-007, FR-011). First extend `code/management/tests/unit/test_charts.py` so that a heatmap with live rows and counts keeps the gap marking and tint while the existing cases pass unchanged, and extend `test_an_editor_changes_the_cases_by_keyboard` in `code/management/tests/browser/test_datasets.py`: the card shows the gaps, their number and the sentence, follows the details in reading order, and changes after a case is added and removed, in both themes and at 320 px; in a wide window it is below the table with the details beside both. Then extend `heatmap` in `components/charts.py`, add the card with its loading, empty, error and ready [states](data-model.md#card-states) in `components/datasets_coverage.py`, and place it with a few lines in `pages/datasets.py`, all in `code/management/management_app/`. Update the Datasets text and the `heatmap` row in `docs/management-frontend.md`, the reading steps in `docs/configuration-guide.md`, and the row of the browser test in `docs/testing.md`.
  Check: the quickstart unit and browser tests and `ci.py check` pass; the page is looked at in both themes next to the issue's images.

## Phase 2: US2 — reuse an existing scenario (P2)

Independent test: store a case with "Billing dispute", then add one with "billing dispute".

- [X] T003 [US2] Suggest scenarios and keep their spelling (FR-008, FR-009, FR-011). First extend `code/management/tests/unit/test_datasets_state.py`: suggestions name each scenario once, also from datasets for judges, and at most 50 that contain the typed text; a known name in another spelling, also with spaces around it, is saved as the shown one and a new one as typed; trying an unclear save again sends the same content; without a successful read the typed name is saved, and during a reload the known names stay in use. Extend the same browser journey so that the editor picks a suggested scenario by keyboard and sees one more case in its row. Then add the [scenario field](data-model.md#scenario-field) to `components/datasets_coverage.py`, the suggestions to `state/datasets_coverage.py`, and use them with a few lines in `state/datasets.py` and `pages/datasets.py`, all in `code/management/management_app/`. Describe suggestions and spelling in `docs/configuration-guide.md`.
  Check: the quickstart unit and browser tests and `ci.py check` pass.

## Dependencies and implementation strategy

T001 → T002 → T003, with no parallel pushes because the tasks share the page, its state
and its tests. US1 is the smallest useful increment.
