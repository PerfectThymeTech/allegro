# Tasks: Console v2 · Releases history and compare

Full commands are in [quickstart](quickstart.md). Write the tests first within
each task. Record observations with `gates.py log` or in the pull request,
never here.

## Phase 1: Foundation — comparison

- [X] T001 Compare two revisions (FR-005, SC-002). First add `code/management/tests/unit/test_revision_changes.py`, then the pure titles and changes in `code/management/management_app/services/revision_changes.py` as [data](data-model.md) defines `Row.title`, `Change.kind`, `Change.title`, `Change.summary`, `Change.added`, `Change.removed` and `Change.lines`: every kind, changed, added and removed objects, names instead of identifiers, defaults, context gaps and ignored layout.
  Check: the quickstart unit test and `ci.py quick` pass; each kind of publishable edit gives a change and equal content gives none.

## Phase 2: US1 — see what is live and what came before (P1)

- [X] T002 [US1] Serve the history and the changes (FR-001, FR-002, FR-005, FR-008, SC-003). First add `code/management/tests/contract/test_releases_api.py` for paging, live first, access, the first revision, the same revision twice, missing and unreadable revisions, private logs and the legacy composition without routes. Add the paged listing to both repositories in `code/management/management_app/adapters/configuration_repository.py`, move the denial helper from `api/configuration.py` to `api/problems.py`, add `api/releases.py` per the [contract](contracts/releases.md) and `Row.author` and `Row.live` in [data](data-model.md), and mount it for v2 in `composition.py`.
  Check: the quickstart contract tests, the existing configuration API and composition tests, and `ci.py quick` pass.
- [X] T003 [US1] Show the revision list (FR-001, FR-002, FR-007). First add `code/management/tests/browser/test_releases.py` for the list, **Load more**, denial and a failure with **Retry**; mount the endpoints in `code/management/tests/editor_app.py`. Add `code/management/management_app/{state,pages}/releases.py` and register the page in `V2` in `page_registry.py` without a legacy entry, updating the affected route inventories in existing tests and the page list in `docs/management-frontend.md`.
  Check: the quickstart browser tests, the existing registry and frame tests, and `ci.py check` pass; the legacy registry is unchanged.

## Phase 3: US2 — see what a revision changed (P1)

- [X] T004 [US2] Show the selected revision, its changes and lines (FR-003, FR-006, FR-009). Extend `code/management/tests/browser/test_releases.py` with a prompt change and the first revision, then add the change row and line comparison to `code/management/management_app/components/changes.py` and use them on the page.
  Check: the quickstart browser tests pass; added and removed lines have a sign and spoken words, and only the selected change's lines reach the browser.

## Phase 4: US3 — compare any two revisions (P2)

- [X] T005 [US3] Compare any two revisions (FR-004, FR-006, SC-001, SC-004). Extend `code/management/tests/browser/test_releases.py` with one keyboard-only journey in both themes through the list, a change and a comparison, the same revision twice, **Close** and stacked cards, with the existing contrast check and axe checks through the test-only `axe-playwright-python`. Then add the pickers and comparison to the page and state.
  Check: the quickstart browser tests pass in both themes; look at the page in each.

## Phase 5: Documentation

- [X] T006 Document viewing history and comparing in `docs/configuration-guide.md`, which now says that no history screen exists, and the endpoints, page and shared components in `docs/management-frontend.md` (FR-009).
  Check: `verify_docs.py` and `ci.py check` pass; the guide says that the page needs the v2 shell and changes nothing.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005 → T006, with no parallel pushes because the
tasks share the page and its tests. US1 is the smallest useful increment.
