# Tasks: Console v2 · Agent Studio inspector

Full commands are in [quickstart](quickstart.md). Write the tests first within
each task. Record observations with `gates.py log` or in the pull request,
never here. "New browser tests" are `code/management/tests/browser/test_studio_inspector.py`.

## Phase 1: US2 — reach settings through tabs (P1)

Independent test: open each tab, edit, change tab and select another agent.

- [X] T001 [US2] Show an agent's settings in tabs (FR-004, FR-005, FR-010, SC-001). First add the new browser tests: every control of today's agent form is offered, **Delete** asks and then closes the inspector, typed text and a chosen handover target survive a tab change but don't carry over to another agent, and the open tab stays open for the next agent. Then add `code/management/management_app/pages/studio_inspector/` with the name, role line, today's **Enabled** switch, **Delete** and the tab bar in `__init__.py` and one function each in `instructions.py`, `handovers.py` and `tools.py`, and the open tab in `code/management/management_app/state/inspector.py` ([data](data-model.md), `Inspector state.Open tab`). Add the optional argument to `tabs()` in `code/management/management_app/components/control_selection.py`. Call the inspector in `code/management/management_app/pages/studio.py` so that only the open tab scrolls; until T005 it shows today's form for communities, and until T004 there is no History tab. Then adjust `code/management/tests/browser/test_studio.py`.
  Check: the quickstart browser tests, the existing tests of the legacy page and of the shared controls, and `ci.py quick` pass; the legacy page is unchanged.

## Phase 2: US1 — see an agent's status and switch it (P1)

Independent test: select an ordinary, an entry, a disabled and a pre-defined agent and use the switch.

- [X] T002 [US1] Complete the agent header (FR-001, FR-002, FR-003). First add `code/management/tests/unit/test_inspector_state.py` for the role line and state words of each kind of agent, the counts, and the changed label before and after saving, with and without personal drafts, and after an undo; and new browser tests for an accepted switch, a refused one and the disabled one with its reason. Then add the switch's reason, the labels and the state words to `__init__.py` and `state/inspector.py` ([data](data-model.md), `Inspector state.Changed` and `Inspector state.Handover count`), and keep a copy of the loaded graph in `code/management/management_app/state/configuration_editor.py`.
  Check: `uv run --no-sync python -m pytest -q tests/unit/test_inspector_state.py` from `code/management`, the quickstart browser tests and `ci.py quick` pass; a refused switch stays as it was and shows today's message.

## Phase 3: US3 — see when an agent changed (P2)

Independent test: publish twelve changes of one agent among others, then open History.

- [X] T003 [US3] Serve an agent's history (FR-006, FR-008, SC-002, SC-003). First add `code/management/tests/contract/test_agent_history_api.py`: only the revisions that changed the agent, ten at a time without gaps or duplicates after a new publication, the creation, more than fifty revisions without records, a never published agent, a gap, an unavailable store, invalid parameters, refused callers with the audit event, no prompt text or account ID in answers and logs, and no route in the legacy composition (extend `test_only_the_v2_shell_serves_the_revision_history` in `code/management/tests/integration/test_management_composition.py`). Then add `code/management/management_app/api/agent_history.py` per the [contract](contracts/agent-history.md) and [data](data-model.md) (`History entry.number`, `History entry.publishedAt`, `History entry.author` and `History entry.created`), and mount it for v2 in `code/management/management_app/composition.py`.
  Check: the quickstart contract tests, the existing composition and Releases tests, and `ci.py quick` pass.
- [X] T004 [US3] Show the history and the last published line (FR-006, FR-007). First add new browser tests for the list with **Show older**, a new agent with "Not published yet", a failure with **Retry** while the other tabs work, the reload after a publication, and a slow answer for an earlier selection; mount the endpoint in `code/management/tests/editor_app.py`. Then add `code/management/management_app/state/agent_history.py`, the History tab in `pages/studio_inspector/history.py` and the line in `__init__.py` ([data](data-model.md), `Inspector state.Last published`).
  Check: the quickstart browser tests and `ci.py quick` pass; times read UTC, and a missing name reads "Author not recorded".

## Phase 4: US4 — edit a community in the same layout (P2)

Independent test: select a custom, an unreachable and a default community.

- [X] T005 [US4] Show communities in the same layout (FR-001 to FR-005). First extend the two test files of T002: the labels "Routable" and "Unreachable", an accepted and a refused switch, today's controls in **Settings** and **Connections**, and a default community that says it is fixed and has no switch. Then add `code/management/management_app/pages/studio_inspector/community.py` and use it in `__init__.py`. Leave out the **Add an agent** form if #351 is merged; otherwise keep it in **Settings**.
  Check: the quickstart browser tests, the T002 unit tests and `ci.py quick` pass.

## Phase 5: Journey and documentation

- [X] T006 Prove keyboard and theme use (FR-009, SC-004). Add one keyboard-only journey to the new browser tests: header switch, tabs, an edit, History with **Show older**, and a community, in both themes and the narrow drawer, with the existing contrast and axe checks. Fix what it finds in `code/management/management_app/pages/studio_inspector/`.
  Check: the quickstart browser tests pass; look at the inspector in both themes next to the issue's images.
- [X] T007 Describe the inspector, its tabs and the history in `docs/configuration-guide.md`, and its modules and the endpoint in `docs/management-frontend.md`.
  Check: `ci.py check` passes, including the documentation check; both guides say that this needs the v2 shell.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005 → T006 → T007, with no parallel pushes because
the tasks share the inspector and its tests. US2 and US1 are the smallest useful
increment. Merge `main` before the last push, so that #351 is taken in.

## Phase 6: Convergence

- [ ] T008 Adapt the two existing v2 browser journeys that still look for today's community form to the inspector layout, per test:shell-browser and Constitution IX (partial). In `test_editors_still_publish_separately` in `code/management/tests/browser/test_shell.py` and `test_candidate_reauthentication_preserves_same_user_draft` in `code/management/tests/browser/test_frame.py`, find the community's **Name** in the **Settings** tab when the v2 shell is used. Keep the legacy lookup and every other assertion, so that the tests still prove separate publishing and a draft that survives signing in again.
  Check: both tests failed before the change and pass with it; `ci.py test` and `ci.py check` pass, including every browser test and not a selection. Record the results with `gates.py log`.
