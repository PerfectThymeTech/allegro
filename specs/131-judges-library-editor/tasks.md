# Tasks: Console v2 · Judges library and editor

Full commands are in [quickstart](quickstart.md). Write the tests first within each
task. Test only what can break: no test per field, label or size. Record observations
with `gates.py log` or in the pull request, never here.

Merge `main` before T001 and before the last push, because #358 changes
`page_registry.py` and the docs too. Don't change `evaluation_store.py`,
`services/evaluation.py`, `models/evaluation.py`, app startup or the sign-in data.

## Phase 1: US1 to US3 — read and change judges

- [X] T001 [US1] Show the judges (FR-001 to FR-008 for reading, FR-016, SC-004).
  - Tests first, in `code/management/tests/unit/test_judges_state.py` with the containers from `code/management/tests/evaluation_double.py`: an editor and a tester read; someone with neither role gets no data; without the setting nothing is read; a link selects its judge and an unknown one selects none; a failed read offers **Retry**; the count is empty until the first read and then follows the list.
  - Add `code/management/management_app/state/judges.py` with `Page.status`, `Page.can_edit`, `Page.rows`, `Page.selected`, `Page.saved` and `Count.last_read` as [data-model.md](data-model.md) defines them, and `code/management/management_app/pages/judges.py` with the list, the judge as text, and every state of FR-016.
  - Register the page after `test` in `V2` in `code/management/management_app/page_registry.py`, with the count as its `badge_provider`.
  - Let `code/management/tests/editor_app.py` start with or without judges, and start `code/management/tests/browser/test_judges.py` with opening a link as a tester.
  - Add the page to the tests that list every page: `code/management/tests/unit/test_frame_components.py`, `code/management/tests/unit/test_start.py`, `code/management/tests/unit/test_session_profile.py`, `code/management/tests/browser/test_frame.py`, `code/management/tests/integration/test_live_composition.py` and `code/tools/tests/test_management_image.py`.
  - Docs (FR-018): the page, its roles and its count in `docs/management-frontend.md`; the page instead of "It has no page" in `docs/architecture.md`; what the page says without the setting in `docs/configuration-guide.md`; the new tests in `docs/testing.md`.

  Check: the quickstart state, route and browser tests and `ci.py check` pass; the legacy pages are unchanged.
- [ ] T002 [US2] Change a judge (FR-005, FR-007, FR-009 to FR-011, FR-015, SC-001, SC-006).
  - Tests first, in `code/management/tests/unit/test_judges_state.py`: a save stores exactly the next version and names it; a tester's save is refused on the server; a conflict stores nothing and keeps the typed text; a suspected secret is refused without being repeated or logged; a stored change with a pending record says so; selecting another judge with unsaved changes asks first.
  - Add `Page.draft`, `Page.question` and the save to `code/management/management_app/state/judges.py`, with the results in [data-model.md](data-model.md#results-of-a-change). Add the fields to `code/management/management_app/pages/judges.py`: `Judge.rubric`, `Judge.scale`, `Judge.reads`, `Judge.appliesTo`, `Judge.channels` and `Judge.maxHandovers` as [data-model.md](data-model.md#values-for-a-new-judge) limits them.
  - Ask before typed text is lost: on another judge or link, on **Load current version**, on another page of the console, and on closing or reloading.
  - Extend the journey in `code/management/tests/browser/test_judges.py` with a save, a conflict and leaving with unsaved changes.

  Check: the quickstart state and browser tests and `ci.py check` pass.
- [ ] T003 [US3] Decide what blocks a release (FR-008, SC-002, SC-003).
  - Tests first, in `code/management/tests/unit/test_judges_state.py`: a rule-based check saves its gate and threshold as a new version; the server refuses a gate for a judge that asks a model and a threshold outside the range, and stores nothing.
  - Add the refusal before the service call in `code/management/management_app/state/judges.py`, and the switch, its reason, the threshold and its sentence in `code/management/management_app/pages/judges.py` for `Judge.gate` and `Judge.gateThreshold` as [data-model.md](data-model.md#values-for-a-new-judge) limits them.
  - Describe the gate rule in `docs/management-frontend.md` (FR-018), and add the gate to the journey in `code/management/tests/browser/test_judges.py`.

  Check: the quickstart state and browser tests and `ci.py check` pass.

## Phase 2: US4 — add and archive judges

- [ ] T004 [US4] Add and archive judges (FR-006, FR-012 to FR-014, SC-005).
  - Tests first, in `code/management/tests/unit/test_judges_state.py`: a new judge is advisory and a retry doesn't add a second one; the starter set adds five; when it stops after two, those stay and the next try adds the other three; without a model name neither the starter set nor a judge that asks a model is added; **New judge** asks first when there is unsaved text; an archived judge leaves the list and the count.
  - Add **New judge**, **Add starter set** with `Page.missing`, and **Archive** with its question to `code/management/management_app/state/judges.py` and `code/management/management_app/pages/judges.py`. New judges get the values in [data-model.md](data-model.md#values-for-a-new-judge), including `Judge.name`, `Judge.model` and `Judge.unsureToPeople`.
  - Describe adding, the starter set and archiving in `docs/management-frontend.md` (FR-018).

  Check: the quickstart state and browser tests and `ci.py check` pass.
- [ ] T005 Finish the one browser journey in `code/management/tests/browser/test_judges.py` (FR-017, SC-007): with the keyboard only, from an empty list through the starter set, a new judge, a change and archiving, in both themes and at 320 px, with the existing axe and contrast checks. Fix what it finds in `code/management/management_app/pages/judges.py`, and complete the test's row in `docs/testing.md`. Collect the proof that the page is off everywhere (constitution X) and record it with `gates.py log`.
  Check: the quickstart browser tests and `ci.py check` pass; look at the page in both themes. `code/tools/tests/test_application_settings_contract.py` still finds the evaluation setting in no Terraform file, `git diff origin/main -- code/infra` is empty, and the legacy console has no Judges page.

## Dependencies and order

T001 → T002 → T003 → T004 → T005. No parallel pushes, because the tasks share the page,
its state and its tests. T001 alone is useful: testers can read the judges.
