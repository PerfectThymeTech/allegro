# Tasks: Console v2 · Export a published version and import it in another environment

Full commands are in [quickstart](quickstart.md). Write the tests first within each task
and test only what can break, not each field, label or size. Record observations with
`gates.py log` or in the pull request, never here. Before each commit, compare the new
product lines with the [table of the plan](plan.md#new-lines): if the total would pass
600, stop and ask the maintainer what to leave out. Keep the design's reuse: no second
validation, list of changes, draft store or upload field.

Paths without a folder in front are below `code/management/management_app/`, and paths
that start with `tests/` are below `code/management/`.

## Phase 1: US1 — export a version (P1)

**Goal**: one complete, repeatable file. **Independent test**: export live twice and an
older version once, then compare the files.

- [ ] T001 [US1] Write the file and serve it (FR-001 to FR-006, FR-015, FR-017, SC-003, SC-004, SC-006). First add `tests/unit/test_version_file.py`: the same version gives the same bytes; one changed prompt line changes one line; the first version and one without newer fields; an old voice; the fixed list of field names that forces a new format; no name from the record, secret or model name; and the example and commands of `docs/version-file.md`, run as written, with a hand change and with a second environment. Add `tests/contract/test_version_transfer.py` and `tests/integration/test_version_transfer.py` for the statuses of the [export](contracts/version-file.md#get-draftv1exportrevisionrevision-): no role and a role lost before the answer, an unknown version, a secret in content or note, a file above the limit, and an audit that isn't available. Then add `written` to `services/version_file.py` with `VersionFile.formatVersion`, `VersionFile.environment`, `VersionFile.revisionNumber`, `VersionFile.releaseNote`, `VersionFile.configuration`, `VersionFile.environmentValues` and `VersionFile.checksum` as [data-model.md](data-model.md#exported-file) defines them, `export` to `services/drafts.py`, the route to `api/drafts.py`, the environment code to `composition.py` and the action and reason to `services/audit.py`. Create `docs/version-file.md` from the first part of the contract and link it from `docs/configuration-guide.md`. In `docs/security.md`, say who can export, what the file holds and what is recorded.
  Check: the quickstart unit, contract and integration tests, `ci.py check` and `verify_docs.py` pass; the existing draft and audit tests pass unchanged.
- [ ] T002 [US1] Add **Export** to the details of a version (FR-001, FR-003, FR-004, FR-006, FR-016). First add `tests/unit/test_version_transfer_state.py`: one click gives one download; each refusal gives its sentence; without the role or without drafts there is no button. Add `tests/browser/test_version_transfer.py` with a download by keyboard. Then add the export to `state/version_transfer.py` and the button with its sentence to `pages/releases.py`. Describe it in `docs/configuration-guide.md`, "View and compare revisions".
  Check: the quickstart unit and browser tests, `ci.py check` and `verify_docs.py` pass.

## Phase 2: US2 and US4 — the server checks a file and makes the draft (P1)

**Goal**: a valid file becomes the own draft, any other changes nothing. **Independent
test**: import each kind of file through the API.

- [ ] T003 [US2] Read, fit and import the file (FR-001, FR-006 to FR-010, FR-012, FR-013, FR-015, SC-001, SC-002, SC-005). First extend `tests/unit/test_version_file.py` with every refused file of the [quickstart](quickstart.md), a file that only a formatter or other line ends changed, a hand change, and the fitting: voice, language, tool, action and server that aren't available here, with who uses them; another address and sign-in; and a remaining rule of a publish. Extend `tests/contract/test_version_transfer.py` and `tests/integration/test_version_transfer.py` for the [import](contracts/version-file.md#put-draftv1import): live and an older version; a check that leaves store and audit untouched; a confirm with and without a draft and with a wrong `replace`; live or the draft changed in between; the same operation sent twice; a confirm with other content than the check, which is checked again; a role lost in between; a body above the limit that a person without the role sends; another person's draft; an approval that ends; and no content, note or file name in a log, audit record or refusal. Then add `read` and `fitted` to `services/version_file.py`, which enforce the same `VersionFile` fields as [data-model.md](data-model.md#exported-file) defines them, `import_file` to `services/drafts.py`, the route to `api/drafts.py`, the limit to `api/configuration.py`, `draft.import` to `services/audit.py` and its label to `services/draft_review.py`. In `docs/security.md`, describe the file as input from outside, its checks, and that address and sign-in never come from it.
  Check: the quickstart unit, contract and integration tests, `ci.py check` and `verify_docs.py` pass; the existing draft tests pass unchanged.

## Phase 3: US3 — see where a version came from (P2)

**Goal**: a version names its origin. **Independent test**: publish an imported draft and
open the version.

- [ ] T004 [US3] Keep the origin from the draft to the version (FR-011, SC-002). First extend `tests/integration/test_version_transfer.py` for each event of the [table](data-model.md#storeddraftorigin-optional), and for "changed" after an edit, a part left out and a hand change, but not after an undone edit, other values of the environment or another order of the same export; drafts and versions without an origin are stored as before; the backend's projection doesn't have it. Extend `tests/unit/test_releases_state.py` for the entry with, without and with a changed origin. Then store `DraftOrigin.environment`, `DraftOrigin.revisionNumber`, `DraftOrigin.content` and `DraftOrigin.note` as [data-model.md](data-model.md#storeddraftorigin-optional) defines them in `adapters/draft_repository.py` and `services/drafts.py`, and `VersionOrigin.environment`, `VersionOrigin.revisionNumber` and `VersionOrigin.changed` as [data-model.md](data-model.md#publicationrecordorigin-optional) defines them in `models/configuration.py`, `services/configuration_publication.py` and `adapters/configuration_repository.py`. Show it through `services/revision_changes.py` and `pages/releases.py`. In `docs/runbooks/configuration-updates.md`, add how to go back to a console without origins, next to the one for release notes, and describe the entry in `docs/configuration-guide.md`.
  Check: the quickstart unit and integration tests, `ci.py check` and `verify_docs.py` pass; the existing publish and runtime projection tests pass unchanged.

## Phase 4: US2 and US4 — import on the page (P1)

**Goal**: the whole way by keyboard. **Independent test**: the browser journey.

- [ ] T005 [US2] Add **Import version** to Releases (FR-001, FR-007 to FR-010, FR-012 to FR-014, FR-016, SC-001, SC-005). First extend `tests/unit/test_version_transfer_state.py`: only the last chosen file counts; each sentence of the [contract](contracts/version-file.md#put-draftv1import); no **Use as my draft** without changes or with a blocker; the question only with a draft; an unclear answer reads the draft and sends nothing again; the file is dropped after use, **Cancel** and leaving. Extend `tests/unit/test_release_card_state.py`: the note is suggested once and doesn't return after the editor cleared it. Extend `tests/browser/test_version_transfer.py` with one keyboard journey in both themes: export, import, question, draft, publish and origin, markup in a name shown as text, a narrow window at the end, and the existing contrast and axe checks. It waits for what the page shows, never for a time. Then add the import to `state/version_transfer.py`, `components/version_import.py`, `pages/releases.py` and `state/release_card.py`, and let the file field in `components/datasets_import.py` accept another ending. Describe it in `docs/configuration-guide.md` with the Mermaid flowchart of the [plan](plan.md#design) directly after the existing draft flow in "Personal drafts in the disposable host", and link the diagram from `docs/version-file.md` and `docs/security.md`. Where `docs/security.md` and `docs/configuration-guide.md` describe this feature's limits, name #297 for what is still due.
  Check: the quickstart unit and browser tests, `ci.py check` and `verify_docs.py` pass; look at the page in both themes against the issue's description; the new product lines are at most 600.

## Dependencies and implementation strategy

T001 → T002, and T001 → T003 → T004 → T005. T005 also needs T002. T002 and T003 touch
different product files but the same tests and guides, so nothing runs in parallel.

T001 and T002 are the smallest useful increment: a file that Git and #721 can use. Until
T005, the import can only be reached through its API. The feature is merged as a whole.
