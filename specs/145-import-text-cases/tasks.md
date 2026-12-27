# Tasks: Console v2 · Datasets: import text cases

Full commands are in [quickstart](quickstart.md). Write the tests first within
each task. Record observations with `gates.py log` or in the pull request,
never here. Merge `main` before T001 and before the last push. Browser tests
wait for what the page shows, never for a fixed time.

## Phase 1: US1 — import many cases at once (P1)

Independent test: import a file with good and bad lines into a dataset, then read the new version.

- [ ] T001 [US1] Check a file (FR-003 to FR-006, FR-012). First add `code/management/tests/unit/test_datasets_import.py` for the module: a damaged line, a very deep and a very long one, a repeated field, an unknown field and text that looks like a secret each give their problem at the right line, also after empty lines and with Windows line endings, while the other lines stay ready; wrong encoding, more than 1 MB and more than 200 cases refuse the file; an empty file and one without good cases say so; a name is a duplicate of one in the dataset or in an earlier good line in another spelling, but not of a bad line; for both limits a dataset without room gets no case, and the number that fits is right; no problem contains text from the file; `check()` refuses a tester and exactly what `save()` refuses for size, also when only the whole stored version is over the limit. Then add `check()` to `services/evaluation.py`, shared with `save()`, and `services/evaluation_import.py` with the [reading](data-model.md#reading), [result](data-model.md#result-for-one-dataset-version) and [problems](data-model.md#problems-and-messages), both in `code/management/management_app/`.
  Check: the quickstart unit tests and `ci.py quick` pass.
- [ ] T002 [US1] Take the pieces and save (FR-001, FR-002, FR-004, FR-006 to FR-010, FR-012). First extend `code/management/tests/unit/test_datasets_import.py` for the state: `test_only_an_editors_pieces_are_decoded` for a tester, someone who lost the role, an ended session, a missing setting, a closed dialog, a piece that is too long and a total above 1 MB; pieces out of order or of an earlier file are ignored; 50 cases add one version that a message names, with a known scenario in its known spelling; every dataset can be chosen, whatever source the page shows; choosing another dataset checks again, and an older open version isn't used; an unknown agent is a warning, and an unreadable live revision is said; a conflict saves nothing, checks the kept lines against the latest version and saves only after a new confirmation; if the dataset can't be read, **Check again** works; an unclear save that is repeated adds one version; `test_an_import_by_someone_who_lost_the_role_saves_nothing`; closing drops the lines; no text or file name is logged, also when the connection itself refuses a piece. One piece fits the connection's limit for a message. Then add the mixin `state/datasets_import.py` with the [states](data-model.md#dialog-states), and connect it with a few lines in `state/datasets.py`, both in `code/management/management_app/`.
  Check: the quickstart unit tests and `ci.py quick` pass.
- [ ] T003 [US1] Show the button and the dialog (FR-001, FR-002, FR-004, FR-006, FR-008, FR-009, FR-013). First add one keyboard journey to `code/management/tests/browser/test_datasets.py`, in both themes and at 320 px with the axe and contrast checks: **Import** opens the dialog with the selected dataset; a file of more than 1 MB is refused without sending it; a file of nearly 1 MB with one bad line shows the number of ready cases and the line; after a colleague saves, the import is refused and the result stays; a second confirmation saves one version, and the message names it; focus returns to **Import**. Extend the existing tests there: no **Import** for a tester or while there is no dataset. Then add `components/datasets_import.py`, and place the button and the dialog with a few lines in `pages/datasets.py`, both in `code/management/management_app/`. Describe the import in `docs/configuration-guide.md`, the modules and the way of the file in `docs/management-frontend.md`, and the journey in `docs/testing.md`.
  Check: the quickstart unit and browser tests and `ci.py check` pass; the page and dialog are looked at in both themes next to the issue's image.

## Phase 2: US2 — learn the format (P2)

Independent test: download the template and check it unchanged.

- [ ] T004 [US2] Offer the template (FR-011). First extend `code/management/tests/unit/test_datasets_import.py`: the template has one case with a single turn and one with several, and both are ready for an empty dataset. Extend the browser journey: the downloaded file is that template. Then add the template of [the contract](contracts/import-file.md) to `services/evaluation_import.py` and its link to `components/datasets_import.py`, both in `code/management/management_app/`, and describe the format in `docs/configuration-guide.md`.
  Check: the quickstart unit and browser tests, the [stays-off tests](quickstart.md#stays-off) and `ci.py check` pass.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004, with no parallel pushes because the tasks share the module, the
state and the tests. US1 is the smallest useful increment.
