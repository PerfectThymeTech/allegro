# Tasks: Agent Studio Handovers tab

Use [quickstart](quickstart.md) for full commands from the repository root.
Write tests first within each task's commit. Record observations in ledger
history or the PR, never here.

No setup or foundation phase is needed: the inspector, the editor actions and the
rules exist. Extend existing tests where one covers the page already, and wait in
browser tests for what the page shows, never for a time.

## Phase 1: US1 — see every handover (P1)

Independent test: the offered rows of every example equal the runtime's answer, and each kind of agent shows its rows.

- [X] T001 [US1] Merge `main`, then add `code/contracts/handover_vectors.py` with an entry in `code/contracts/README.md`, and the row function in `code/management/management_app/services/handover_rows.py` (FR-001–003, SC-001). First extend `code/backend/tests/unit/test_handover_rules.py` to compare `destinations` with every example, and add `code/management/tests/unit/test_handover_rows.py` to compare the offered rows with the same examples and to check each row and "not offered" reason of the [Row tables](data-model.md). The examples cover each kind of agent, a disabled agent, colleague and community, a community that isn't routable, a connected community with a usable and with an unusable entry agent, and nothing left for Routing.
  Check: `ci.py quick` (quickstart) passes in both applications, with `code/backend/src` unchanged.
- [X] T002 [US1] Show the rows in `code/management/management_app/pages/studio_inspector/handovers.py` and count the removable ones in `code/management/management_app/state/inspector.py` (FR-001–004, FR-009–010, FR-013). Colleagues keep a working remove button and today's form stays below the list until T003. First extend `code/management/tests/unit/test_handover_rows.py` for no rows without the editor role, and update the count in `code/management/tests/unit/test_inspector_state.py` and the Handovers steps in `code/management/tests/browser/test_studio_inspector.py`. Describe the rows in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` pass, including the unchanged `code/management/tests/browser/test_configuration_editor.py`.

## Phase 2: US2 — add or remove a colleague (P1)

Independent test: with the keyboard only, add a colleague through the filter, then remove it.

- [X] T003 [US2] Replace the form in `code/management/management_app/pages/studio_inspector/handovers.py` with **Add a handover target**, its filter and the group **Same community**, and add refusals, the limit, restoring and the focus after adding and removing (FR-004, FR-007–009, FR-011–012, SC-003). First extend `code/management/tests/unit/test_handover_rows.py`: only allowed targets are offered and disabled ones labelled; a refusal shows its message, changes nothing and disappears after another selection; a target that was deleted or linked in the meantime is refused; the limit disables adding and refuses a request that arrives anyway; removing and adding again gives the same draft, also after a save; a lost editor role is refused. Update the Handovers steps in `code/management/tests/browser/test_studio_inspector.py` and both guides.
  Check: `ci.py quick` and `ci.py test` pass.

## Phase 3: US3 — connect the agent's community (P2)

Independent test: add a connection from one agent, see it on a colleague, and remove it there.

- [X] T004 [US3] Add the group **Other communities** with its note, and removal of a connection with its dialog, to `code/management/management_app/pages/studio_inspector/handovers.py` (FR-005, FR-007–008, FR-011). First extend `code/management/tests/unit/test_handover_rows.py`: the connection belongs to the agent's community and shows on a colleague, cancelling changes nothing, the limit applies, and removing and adding again gives the same draft. Describe it in `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` pass.

## Phase 4: US4 — choose where Routing leads (P2)

Independent test: remove a community from Routing's list and add it again.

- [X] T005 [US4] Add and remove Routing's communities, with the dialog, in `code/management/management_app/pages/studio_inspector/handovers.py` (FR-006–007). First extend `code/management/tests/unit/test_handover_rows.py`: adding and removing changes only that community's setting, works at the limit, and cancelling changes nothing. Describe it in `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` pass.
- [ ] T006 [US4] Extend the keyboard journey in both themes in `code/management/tests/browser/test_studio_inspector.py`, once in the narrow drawer: filter and add a colleague, remove it and follow the focus, close the list with Esc without closing the drawer, and cancel and confirm a dialog (FR-012, SC-002, SC-004). Correct what it finds in `code/management/management_app/pages/studio_inspector/handovers.py`, add a row for `test_studio_inspector.py` to `docs/testing.md`, and compare the tab with the image in #164 as the quickstart describes. Merge `main` before the last push.
  Check: `ci.py test` and `ci.py check` pass, and both themes match the layout and character of the image.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005 → T006. Phase 1 alone is a usable increment.
One commit per task and no parallel work, because the tasks share the tab and its
test file.
