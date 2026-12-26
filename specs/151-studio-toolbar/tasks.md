# Tasks: Agent Studio toolbar and reachability

Use [quickstart](quickstart.md) for full commands from the repository root.
Write tests first within each task's commit. Record observations in ledger
history or the PR, never here.

No setup or foundation phase is needed: the editor state, actions and rules
exist.

## Phase 1: US1 — add from one menu (P1)

Independent test: add one item of each kind from the menu and cause one refusal.

- [X] T001 [US1] Add the Add menu with its five dialogs in `code/management/management_app/components/studio_menu.py`, place it in the studio bar of `code/management/management_app/pages/studio.py`, show only Tools in the inspector without a selection, and rename the narrow button to "Tools" (FR-001–003, FR-009, FR-011–012). First add `code/management/tests/unit/test_studio_toolbar.py`: each add changes the unsaved changes and selects the item from the spec; a refused or invalid add keeps the dialog open with a message and changes nothing; a lost editor role is refused; each unavailable entry of the [Add entry table](data-model.md) gives its reason. Update the drawer test in `code/management/tests/browser/test_studio.py` to "Tools" only, and describe the menu in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` (quickstart) pass, including the unchanged `code/management/tests/browser/test_configuration_editor.py`.

## Phase 2: US2 — see and fix problems (P1)

Independent test: load every kind of problem, use each action, and see the bar disappear.

- [X] T002 [US2] Add the warnings and the bar in `code/management/management_app/components/studio_warnings.py` and place it below the canvas in `code/management/management_app/pages/studio.py` (FR-005–007, FR-009, SC-003). First extend `code/management/tests/unit/test_studio_toolbar.py`: which warnings appear and in which order for the [Warning table](data-model.md), an unusable entry agent listed only once, no bar without problems, what each fix changes, a fix that skips communities without the problem any more, a lost editor role, and that a configuration without a blocking line is not refused by the existing publishing validation for an entry agent, a routing description or a missing pre-defined agent. Describe the bar in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` pass.

## Phase 3: US3 — test and notice from anywhere (P2)

Independent test: check Test agent with and without the tester role, then read the navigation entry on another page.

- [X] T003 [US3] Add Test agent to `code/management/management_app/components/studio_menu.py` and place it in `code/management/management_app/pages/studio.py` (FR-004). First extend `code/management/tests/unit/test_studio_toolbar.py` for both roles, and check that the button leaves the page through today's warning about unsaved changes. Describe it in `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` pass.
- [ ] T004 [US3] Add the count and its state to `code/management/management_app/components/studio_warnings.py` and show it on the Agent Studio link in `code/management/management_app/components/frame.py`, v2 only (FR-008, FR-011). First extend `code/management/tests/unit/test_studio_toolbar.py`: a community with several problems counts once, unsaved changes win over the last read, a failed read or a user without the editor role gives no number and triggers no error, and today's console has no count. Describe it in `docs/management-frontend.md`.
  Check: `ci.py quick` and `ci.py test` pass.
- [ ] T005 [US3] Add one keyboard-only journey in both themes to `code/management/tests/browser/test_studio.py`: close a dialog without saving and get focus back on Add, add an item, get a refusal, correct it, fix a warning, and read the count on another page (FR-010, SC-001, SC-002, SC-004). Correct what it finds in the two new modules, and update the `test_studio.py` row in `docs/testing.md`. Compare the page with the images in #151 in both themes as the quickstart describes.
  Check: `ci.py test` and `ci.py check` pass, and both themes match the layout and character of the images.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005. T001 alone is a usable increment; T004 needs
the warnings of T002. One commit per task and no parallel work, because the
tasks share the page and the test file.
