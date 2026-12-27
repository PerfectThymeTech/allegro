# Tasks: Console v2 · Simulated callers library and editor

Full commands are in [quickstart](quickstart.md). Write the tests first within each
task. Test only what can break: no test per field, label or size. Browser tests wait for
what the page shows, never for a number of milliseconds. Record observations with
`gates.py log` or in the pull request, never here.

Merge `main` before T001 and before the last push. T001 starts only when `main` contains
#418. Don't change `evaluation_store.py`, `state/datasets.py`, app startup or the sign-in
data. Paths below are under `code/management/`, except those that start with `code/` or
`docs/`.

## Phase 1: Foundation — shared functions and server checks

- [X] T001 Share the common functions and refuse callers that can't work (FR-007, FR-008, FR-011, SC-002).
  - Tests first, in `tests/integration/test_evaluation.py`: a caller for both channels is refused; a judge that applies only to datasets or to the other channel is refused with its position; a stored caller stays readable after its judge stops fitting, and its next save is refused.
  - Add the one function that says whether a judge fits to `management_app/models/evaluation.py`, and both refusals to `management_app/services/evaluation.py`, inside the existing lock.
  - Move the helpers that name no judge from `management_app/state/judges.py` to `management_app/state/evaluation_page.py`, and the leave question, the count probe and the asking dialog from `management_app/pages/judges.py` to `management_app/components/evaluation_page.py`, as [plan.md](plan.md#design) lists them. Judges keeps its names and its behavior.
  - Docs (FR-019): the two refusals in the evaluation module section of `docs/architecture.md`.

  Check: `tests/integration/test_evaluation.py`, `tests/unit/test_judges_state.py` and `tests/browser/test_judges.py` pass, the two Judges files without an edit; `ci.py check` passes.

## Phase 2: US1 — read what a caller does

- [X] T002 [US1] Show the callers (FR-001 to FR-006 for reading, FR-016, FR-017, SC-003).
  - Tests first, in `tests/unit/test_callers_state.py` with the containers from `tests/evaluation_double.py`: an editor and a tester read; someone with neither role gets no data; without the setting nothing is read; a link selects its caller, and one to an archived caller says so; a failed read offers **Retry**; the count is empty until the first read; a live revision that is slow or can't be read changes only its step and blocks no selection; the last selection wins.
  - Add `management_app/state/callers.py` with `Page.status`, `Page.can_edit`, `Page.rows`, `Page.judges`, `Page.selected`, `Page.saved`, `Page.live` and `Count.last_read` as [data-model.md](data-model.md) defines them, `management_app/pages/callers.py` with the strip, the list and every state of FR-017, and `management_app/components/caller_editor.py` with the caller as text.
  - Register `/callers` after `test` in `V2` in `management_app/page_registry.py`, with the count as its `badge_provider`.
  - Let `tests/editor_app.py` start with or without callers, and start `tests/browser/test_callers.py` with opening a link as a tester.
  - Add the page to the tests that list every page: `tests/unit/test_security.py`, `tests/unit/test_frame_components.py`, `tests/unit/test_start.py`, `tests/unit/test_session_profile.py`, `tests/browser/test_frame.py`, `tests/integration/test_live_composition.py` and `code/tools/tests/test_management_image.py`. Raise a limit of tab stops in `tests/browser/` or `code/e2e/tests/test_live_journey.py` when the new entry reaches it; remove no step.
  - Docs (FR-019): the page, its roles, its strip and its count in `docs/management-frontend.md`; the page in the diagram and text of `docs/architecture.md`; what the page says without the setting in `docs/configuration-guide.md`; the new tests in `docs/testing.md`.

  Check: the quickstart state, page-list and browser tests and `ci.py check` pass; the legacy pages are unchanged. CI runs the image test.

## Phase 3: US2 — change a caller

- [X] T003 [US2] Change a caller (FR-006 to FR-009, FR-011 to FR-014, FR-016, SC-001, SC-002, SC-005).
  - Tests first, in `tests/unit/test_callers_state.py`: a save stores exactly the next version and names it; a tester's save is refused on the server; a conflict stores nothing and keeps the text; a lost answer is looked up and counts as saved, also when a short text had spaces around it; an answer that stays unclear keeps the text; a suspected secret is refused without being repeated or logged; a channel change marks a judge that stops fitting, and saving waits until it is removed; saving an archived caller is refused and keeps the text; a chosen judge that was archived is marked with its name; selecting another caller with unsaved changes asks first.
  - Add `Page.draft`, `Page.problems`, `Page.question` and the save to `management_app/state/callers.py`, with the results in [data-model.md](data-model.md#results-of-a-change). Add the fields to `management_app/components/caller_editor.py`: `Caller.name`, `Caller.summary`, `Caller.instructions`, `Caller.channel`, `Caller.persona` with its [suggestions](research.md#suggestions), `Caller.limits`, `Caller.successCriteria` and `Caller.judges` as [data-model.md](data-model.md#values-of-a-caller) limits them.
  - Ask before typed text is lost: on another caller or link, on **Load current version**, on another page of the console, and on closing or reloading.
  - Extend `tests/browser/test_callers.py` with a save, a conflict and leaving with unsaved changes.
  - Docs (FR-019): changing a caller, its limits, fitting judges and conflicts in `docs/management-frontend.md`.

  Check: the quickstart state and browser tests and `ci.py check` pass.

## Phase 4: US3 — add and archive callers

- [X] T004 [US3] Add and archive callers (FR-003, FR-010, FR-012, FR-015, SC-001, SC-004).
  - Tests first, in `tests/unit/test_callers_state.py`: a new caller starts with only the fitting judges whose gate is on, or with none; it is stored only by its first save, and a retry after a lost answer doesn't add a second one; **New caller** asks first when there is unsaved text; a tester can't open a new caller; an archived caller leaves the list and the count, and its question says that unsaved changes are lost.
  - Add **New caller** with the values in [data-model.md](data-model.md#values-of-a-caller), and **Archive** with its question, to `management_app/state/callers.py` and `management_app/pages/callers.py`.
  - Docs (FR-019): adding and archiving in `docs/management-frontend.md`.

  Check: the quickstart state and browser tests and `ci.py check` pass.
- [X] T005 Add the one keyboard journey to `tests/browser/test_callers.py` (FR-018, SC-004, SC-006): from an empty list through a new caller, a change and archiving, in both themes and at 320 px, with the existing axe and contrast checks. Fix what it finds in `management_app/pages/callers.py` and `management_app/components/caller_editor.py`, and complete the tests' row in `docs/testing.md`. Collect the proof that the page is off everywhere (constitution X) and record it with `gates.py log`.
  Check: the quickstart browser tests and `ci.py check` pass; look at the page in both themes. `code/tools/tests/test_application_settings_contract.py` still finds the evaluation setting in no Terraform file, `git diff origin/main -- code/infra` is empty, and the legacy console has no Simulated callers page.

## Dependencies and order

T001 → T002 → T003 → T004 → T005. No parallel pushes, because the tasks share the page,
its state and its tests. T002 is useful alone: testers can read the callers.
