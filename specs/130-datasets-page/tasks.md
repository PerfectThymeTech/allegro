# Tasks: Console v2 · Datasets page

Full commands are in [quickstart](quickstart.md). Write the tests first within
each task. Record observations with `gates.py log` or in the pull request,
never here. Merge `main` before T001 and before the last push.

## Phase 1: US1 — find a dataset and read its cases (P1)

Independent test: store datasets from different sources and read them as a tester.

- [ ] T001 [US1] Read datasets in the page state (FR-001 to FR-006, FR-012, FR-013). First add `code/management/tests/unit/test_datasets_state.py` with the existing `tests/evaluation_double.py`: an editor and a tester read, a user with neither role gets no data, a role that ends stops working, a missing setting reads nothing, the filter keeps or moves the selection, an unknown linked ID shows the list, the last selection wins over a slow earlier one, a failure can be retried, a missing agent is noted only when the live revision was read, a tester receives no agent names, and no name or case text is logged. Then add `code/management/management_app/state/datasets.py` with `List.rows`, `List.total`, `List.count`, `Details.cases`, `Details.readOnly` and `Details.agentNote` as [data-model.md](data-model.md#shown) defines them.
  Check: the quickstart unit test and `ci.py quick` pass.
- [ ] T002 [US1] Show the page (FR-001 to FR-006, FR-012, FR-014). First add `code/management/tests/browser/test_datasets.py` with a tester who opens a linked dataset while signed out, signs in, reads a case by keyboard and sees the count; mount the evaluation service in `code/management/tests/editor_app.py`. Then add `code/management/management_app/pages/datasets.py` with the table, filter, details, states and the client component of the [plan](plan.md#design), and register the page in `V2` in `code/management/management_app/page_registry.py` with its count and without a legacy entry. Update the route inventories in the existing tests, the page list and text in `docs/management-frontend.md`, and the module text and existing diagram in `docs/architecture.md`.
  Check: the quickstart browser test, the existing registry, frame and session tests, and `ci.py check` pass; the legacy registry is unchanged.

## Phase 2: US2 — create a dataset and change its cases (P1)

Independent test: create a dataset, add a case and remove it, then read all three versions.

- [ ] T003 [US2] Save changes from the page state (FR-007 to FR-010, FR-013). First extend `code/management/tests/unit/test_datasets_state.py`: each change saves one version, a tester's change is refused, a conflict keeps the typed text and the next save works, a conflicting removal removes nothing, an unclear save that arrived counts as saved, also when someone else saved after it, one that didn't arrive can be tried again without saving twice (also for a new dataset), a pending audit record still counts as saved, and a refused value names its field. Then add the three changes with `Save.startsFrom` and `Save.datasetId` as [data-model.md](data-model.md#changes) defines them, and the [results](data-model.md#result-of-a-save), to `code/management/management_app/state/datasets.py`.
  Check: the quickstart unit test and `ci.py quick` pass.
- [ ] T004 [US2] Offer the changes on the page (FR-007 to FR-010, FR-014). First extend the journey in `code/management/tests/browser/test_datasets.py`: an editor adds a case by keyboard, meets a conflict that keeps the text, saves, and removes a case after confirming. Then add the two dialogs, the confirmation and the messages to `code/management/management_app/pages/datasets.py`, for editors only.
  Check: the quickstart browser test and `ci.py quick` pass; focus returns as the [plan](plan.md#design) says.

## Phase 3: US3 — look at an older version (P2)

Independent test: save three versions and open the first.

- [ ] T005 [US3] List and open versions (FR-011, FR-012, FR-014, SC-005). First extend `code/management/tests/unit/test_datasets_state.py` so that an older version is read-only for editors too, and finish the journey in `code/management/tests/browser/test_datasets.py` with an older version and the way back, in both themes and at 320 px, with the existing axe and contrast checks. Then add **Versions** with `VersionRow.author` as [data-model.md](data-model.md#shown) defines it, and a notice that shows only while an older version is open, to `state/datasets.py` and `pages/datasets.py` in `code/management/management_app/`.
  Check: both quickstart tests pass; the page is looked at in both themes next to the issue's images.

## Phase 4: Documentation

- [ ] T006 Describe reading, changing and versions of datasets in `docs/configuration-guide.md`, including that the page needs the v2 shell and the setting, and that the setting stays off until the privacy review (#273). Add the browser suite to the table in `docs/testing.md`.
  Check: `ci.py check` passes, including the documentation checks, and so do the [stays-off](quickstart.md#stays-off) tests; log their results with `gates.py log`.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005 → T006, with no parallel pushes because the
tasks share the page and its tests. US1 is the smallest useful increment.
