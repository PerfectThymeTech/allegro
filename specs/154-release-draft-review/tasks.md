# Tasks: Console v2 · Releases draft review and rollback

Full commands are in [quickstart](quickstart.md). Write the tests first within
each task. Record observations with `gates.py log` or in the pull request,
never here. Everything stays in the synthetic draft composition (FR-012).

## Phase 1: Foundation — who and which draft

- [X] T001 Store what a reader needs (FR-001, FR-006, FR-009, FR-010). First add `code/management/tests/integration/test_draft_review.py` for a draft that keeps its identifier until it ends, the author's name, and commands that end a draft. Then add `Draft.draftId`, `Draft.author`, `Command.draftId` and `Command.ended` as [data-model.md](data-model.md#stored-fields) defines them to `code/management/management_app/adapters/draft_repository.py`, taking the name from the session through `DraftScope` in `security.py` without comparing or printing it.
  Check: the new test, the quickstart's existing draft and privacy tests, including recovery, and `ci.py quick` pass; the name is in the draft only, never in a receipt, audit record or log.

## Phase 2: US1 — review my draft (P1)

- [X] T002 [US1] Serve the drafts and one draft's changes (FR-001, FR-002, FR-003, FR-008, FR-009, FR-012, SC-003, SC-004). First add `code/management/tests/contract/test_draft_review.py` for the [contract](contracts/draft-review.md): own and colleague's draft; tester, anonymous, other environment and other tenant; changes after live moved on; a changed item in two drafts; published, discarded and unknown drafts; history beyond 20 entries; an unchanged store after reading, also with an expired draft; and logs without draft content or author names, also after a failure. Extend `code/management/tests/integration/test_management_composition.py` and `test_live_composition.py`: the new routes answer 404. Then add `adapters/draft_reader.py`, `services/draft_review.py` and `api/draft_review.py` in `code/management/management_app/`, returning `DraftRow.id`, `DraftRow.mine`, `DraftRow.author`, `DraftRow.items`, `DraftRow.savedAt`, `DraftChange.key`, `DraftChange.kind`, `DraftChange.title`, `DraftChange.summary`, `DraftChange.added`, `DraftChange.removed`, `DraftChange.lines`, `DraftChange.overlap`, `HistoryEntry.action` and `HistoryEntry.at` as [data-model.md](data-model.md#draft-row) defines them, mount them in `compose_synthetic_drafts`, describe the endpoints in `docs/management-frontend.md`, and correct "Personal draft isolation" in `docs/security.md`, which says that peers cannot read drafts: who may read one, the stored name, and the threat of reading turning into changing.
  Check: the quickstart contract and integration tests and `ci.py check` pass; no answer holds a version, account ID or owner value.
- [X] T003 [US1] Show my draft on Releases and discard from it (FR-001, FR-002, FR-004, FR-005, FR-008, FR-009, FR-011). First add `code/management/tests/unit/test_draft_review_state.py` for a late answer, a draft that ended, a stale discard, unsaved edits, and events sent without the draft host, which are refused without a request, and extend `code/management/tests/unit/test_frame_components.py`: without personal drafts the Releases page renders as today. Then add `components/draft_rows.py`, `components/draft_card.py` and `state/draft_review.py` in `code/management/management_app/`, use them in `pages/releases.py` only with `personal=True`, set by `state/drafts.py`, and describe the review in `docs/configuration-guide.md` and `docs/management-frontend.md`.
  Check: the quickstart unit tests, the existing Releases browser tests and `ci.py check` pass; live stays selected at first, the revision list works when the drafts fail, and discarding uses #129's operation.

## Phase 3: US2 — go back to an earlier revision (P1)

- [X] T004 [US2] Load a revision into the caller's draft (FR-003, FR-006, FR-007, FR-010, SC-002, SC-003). First extend `code/management/tests/integration/test_draft_review.py` with loading without a draft, with one, with `replace` that doesn't match, a stale version, a colleague's version for loading and for discarding, live moved on, equal to live, unknown and invalid revisions, a repeated operation, the kept retention limit and publishing the loaded draft, and `code/management/tests/integration/test_audit_privacy.py` with the new action. Then add `load` to `code/management/management_app/services/drafts.py` and `Receipt.action` as [data-model.md](data-model.md#stored-fields) defines it to `services/audit.py` and `adapters/draft_repository.py`.
  Check: the quickstart integration tests and `ci.py check` pass; every refusal leaves the draft and live unchanged, and live changes only on publish.
- [X] T005 [US2] Add **Load into my draft** (FR-006, FR-007, FR-008, FR-011). First extend `code/management/tests/unit/test_draft_review_state.py` with load, confirm, cancel, conflict, refusal with its reason and unsaved edits. Then add the button to earlier revisions in `code/management/management_app/pages/releases.py` and the steps to `state/draft_review.py`. The confirmation says that the current draft is replaced and can't be brought back. In `docs/configuration-guide.md`, replace the advice to enter earlier values by hand for the draft host and extend its Mermaid draft flow with no draft, replace, cancel, refused and published.
  Check: the quickstart unit tests and `ci.py check` pass; `verify_docs.py` accepts the guide and its diagram.

## Phase 4: US3 — read a colleague's draft (P2)

- [X] T006 [US3] Show colleagues' drafts read-only (FR-001, FR-003, FR-005, FR-008). First extend `code/management/tests/unit/test_draft_review_state.py`: a colleague's draft offers no action and sends no command, and a missing name reads "Author not recorded". Then show their rows and card in `code/management/management_app/components/draft_rows.py` and `draft_card.py`, and say next to **Save draft** in `pages/community_agent.py` and `pages/settings.py` that other editors can read the draft. Say in "Personal drafts in the disposable host" in `docs/configuration-guide.md` who can read a draft and that its author's name is stored with it.
  Check: the quickstart unit tests, the existing draft browser tests and `ci.py check` pass; pages without personal drafts keep their text.

## Phase 5: One journey

- [ ] T007 Prove the whole page once (FR-011, SC-001, SC-002, SC-005). Add `code/management/tests/browser/test_draft_review.py`: one keyboard-only journey in both themes that reads a change, discards it after confirming, cancels and then confirms a replacement with an earlier revision, and opens a colleague's draft, with the existing contrast and axe checks and stacked cards below 1180 px. Fix what it finds in the modules from T003, T005 and T006.
  Check: the quickstart browser tests and `ci.py check` pass; look at the page in both themes against the issue's images.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005 → T006 → T007, without parallel work because
the tasks share the draft service, the page and its tests. US1 is the smallest
useful increment.
