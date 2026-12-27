# Tasks: Console v2 · Agent Studio Tools tab

Full commands are in [quickstart](quickstart.md). Write the tests first within
each task. Record observations with `gates.py log` or in the pull request,
never here. Paths without a folder are below `code/management/management_app/`;
"Studio tests" are `code/management/tests/browser/test_studio_inspector.py` and
`test_studio.py`, which are extended and not copied. Browser tests wait for what the
page shows, never for a time. Merge `main` before the first code change and before
each session's last push.

## Phase 1: US1 — see an agent's tools and whether they work (P1)

Independent test: select an agent with a tool in each state and one with several
problems at once.

- [X] T001 [US1] Decide the state of a row (FR-002, FR-003, SC-001). First add `code/management/tests/unit/test_agent_tools.py`: for every combination of a turned off, changed or missing tool or connection, a blocked tool, connection or action, an unreviewed action, an unknown destination, no output left, and constraints or a reviewed input schema that aren't valid, the order of [data](data-model.md) holds, and the state is Reviewed exactly when `CapabilityPolicy.authorize` refuses no permitted action, called with an input that meets every valid schema, with the draft as both the pinned and the current revision and an enabled agent and community. Also cover valid constraints that no input meets, by their type and by an internal reference that leads nowhere (Reviewed, while no call passes), unreadable blocks, a tool without a connection, and a tool that left the reviewed catalog. Extend `code/management/tests/unit/test_configuration_draft.py`: without the switch the rows of such a tool raise the same error as today, with it they don't, also after a save; and `test_only_the_v2_shell_serves_the_revision_history` in `code/management/tests/integration/test_management_composition.py`: only the v2 composition sets the switch. Then add the switch `EditorServices.v2`, off by default, which `EditorDraft` carries (FR-014), and set it from `registry.v2` in `composition.py` and `code/management/tests/editor_app.py`. Add `services/agent_tools.py` ([data](data-model.md), `Row.name`, `Row.connection`, `Row.state` and `Row.actions`), and let `tool_rows`, `connection_rows` and `assignment_rows` in `state/configuration_editor.py` keep, with the switch on, a tool that left the catalog with its helper for `Row.name`, so that the module is used outside its tests.
  Check: the new unit tests, `tests/unit/test_configuration_draft.py`, the composition tests, `ci.py quick` and the module check of `ci.py check` pass; `services/capability_policy.py` is unchanged.
- [X] T002 [US1] Serve the blocked tools of an agent (FR-002, FR-011, SC-003). First add `code/management/tests/contract/test_agent_tools_api.py`: only this agent's assignments, a never published agent, a missing, invalid and slow record, invalid parameters, refused callers with the audit event, and nothing in answers and logs that the contract excludes. Extend `test_only_the_v2_shell_serves_the_revision_history` as well, so that the legacy composition has no such route. Then add `api/agent_tools.py` per the [contract](contracts/blocked-tools.md) and [data](data-model.md) (`Blocks.toolIds`, `Blocks.connectionIds` and `Blocks.assignments`), and mount it for v2 in `composition.py`.
  Check: the contract tests, the composition tests and `ci.py quick` pass.
- [X] T003 [US1] Show the rows (FR-001, FR-002, FR-003). First extend the Studio tests: rows with name, "read only", connection and state; one failure with **Retry** during which an edit still works; a slow answer for an earlier selection; the reload after a publication; a pre-defined agent. Mount the endpoint in `code/management/tests/editor_app.py`. Then hand the names of the known destinations to `EditorServices` in `state/editor_draft.py` (empty by default), `composition.py` and `code/management/tests/editor_app.py`, add `state/agent_tools.py`, whose values are empty without the editor role, and show the rows in `pages/studio_inspector/tools.py` above today's form, which stays until T005.
  Check: the Studio tests and `ci.py quick` pass.

## Phase 2: US3 — limit or remove a tool (P1)

Independent test: change actions and constraints, try to turn off the last action,
enter invalid constraints and remove the tool.

- [X] T004 [US3] Open a row in place and edit it (FR-004, FR-005, FR-007, FR-009, FR-012, FR-014). First add unit tests to `test_agent_tools.py` for removing a tool that left the catalog, refused constraints that aren't a schema, accepted ones that are a schema no input meets, an action beyond the limit, and a change without the editor role; add to `code/management/tests/unit/test_configuration_draft.py` that without the switch constraints that aren't a schema are accepted and turning off the last action removes the tool, as today; adjust the existing tests that expect the open form, and extend the Studio tests: the named blocked action, the refused last action with its message, the sentence at the constraints field, refused constraints there with the typed text kept and the previous ones unchanged, typed constraints that survive a tab change, the warning only for a published tool and for every tool while a saved personal draft changes the agent, "Changed in draft", and the focus on the next row after removing one. Then add the open row to `pages/studio_inspector/tools.py` and `state/agent_tools.py` ([data](data-model.md), `Row.published`, `Tab.openRow` and `Tab.constraints`) and the removal and, only with the switch of T001, the schema check to `state/editor_draft.py`. Today's form now lists only the tools the agent doesn't have.
  Check: the unit and Studio tests, `ci.py quick` and the unchanged tests of today's page pass.

## Phase 3: US2 — add a reviewed tool (P1)

Independent test: add a tool with one action, one with several, and try one whose
connection is missing.

- [X] T005 [US2] Add a reviewed tool (FR-006, FR-008). First add unit tests to `test_agent_tools.py`: an unconfigured tool is turned on, a configured one that is off stays off, a missing connection and a full agent or configuration are refused on the server; and extend the Studio tests: the filter, the disabled tool that names its connection, one action preselected, several actions that ask for a choice, a chosen tool dropped with the selection, the disabled button with its reason, and the focus on **Add a reviewed tool** after removing the last row. Then add the list to `pages/studio_inspector/tools.py` and `state/agent_tools.py` ([data](data-model.md), `Tab.pendingTool` and `Tab.limit`), the method that adds a tool to `state/editor_draft.py`, and a name for the limit in `services/configuration_validation.py`. Remove today's form from the tab.
  Check: the unit and Studio tests and `ci.py quick` pass; publishing and the tab use the same limit.

## Phase 4: US4 — manage tools and connections (P2)

Independent test: do everything that today's Tools section offers in the dialog.

- [X] T006 [US4] Move the Tools section into a dialog (FR-009, FR-010, SC-002). First extend the Studio tests: every control of today's section is in the dialog, the tab shows a change made there, the warning stands above the lists, and it opens from the tab, the empty inspector and the narrow **Tools** button and returns the focus; adjust the existing tests that expect the section in the empty inspector and behind the narrow button. Then add `pages/studio_inspector/manage_tools.py`, which shows `tools()` from `pages/tools.py` unchanged, and change `pages/studio.py` by a few lines: no section, a hint when nothing is selected, and the button that opens the dialog.
  Check: the Studio tests, the tests of today's page and `ci.py quick` pass; `pages/tools.py` and the canvas are unchanged.

## Phase 5: Journey and documentation

- [X] T007 Prove keyboard and theme use (FR-013, SC-004). Extend the keyboard journey of the inspector in `code/management/tests/browser/test_studio_inspector.py`: add, limit, remove and manage, in both themes and the narrow drawer, with the existing contrast and axe checks. Fix what it finds in the files of this feature.
  Check: the Studio tests pass; look at the tab in both themes next to the issue's image.
- [ ] T008 Describe the tab, with a short table of the four states, and the dialog in `docs/configuration-guide.md`, and the modules and the endpoint in `docs/management-frontend.md`.
  Check: `ci.py check` passes, including the documentation check; both guides say that this needs the v2 shell.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005 → T006 → T007 → T008, with no parallel pushes because
the tasks share the tab and its tests. US1 is the smallest useful increment. Each
phase leaves every control reachable, so the branch works after each push. If #338 is
merged before T004, leave out both warnings.
