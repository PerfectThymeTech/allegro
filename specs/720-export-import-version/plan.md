# Implementation Plan: Console v2 · Export a published version and import it in another environment

**Branch**: `copilot/feature-console-v2-export-import` | **Date**: 2027-01-02 | [Spec #720](spec.md)

## Summary

One new module writes, reads and fits the file. The import is one more way to
replace the editor's draft, next to **Load into my draft**, and uses the same
validation, list of changes, store and audit. The draft keeps the origin, and the
publish writes it into the new version. About 611 new lines of product code, see
[New lines](#new-lines). See [decisions](research.md), [data](data-model.md) and
the [file format](contracts/version-file.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, privacy, breaking", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

## Technical Context

Existing Python, FastAPI and Reflex management application with its Cosmos DB
configuration store, drafts and audit. No new dependency, service, store, setting,
role or infrastructure. The backend isn't touched: it never receives the publication
record.

Rationale: The server already knows how to replace a draft safely (`draft.load`), what differs from live (`compare`), what a publish accepts (`validator`) and which tools are approved here (`ApprovedCapabilities`). The import only has to turn a file into a configuration for these. Rejected: an import that publishes directly (it would go around Test Lab, Quality and approval), and a stored upload between check and confirm (a new store with its own lifetime and access rules).

## Design

Flow: **Export** → server checks role and secrets, writes the audit record → the browser saves the file. **Import version** → choose a file → server checks and fits it, stores nothing → the card shows changes and what is missing → **Use as my draft** → if there is a draft, "Replace your draft?" → server checks and fits the same file again and stores the draft → the draft opens on **Releases** with its check. If live or the draft changed in between, nothing is stored and the page asks to check again. If the result is unknown, the page reads the draft and sends nothing again.

Layout: **Export** is in the details card of a version, before **Load into my draft**, with one sentence below about what isn't included. **Import version** is in the page header before **Compare revisions**. The import uses the right column, where details, comparison and draft appear. Under 1180 px the column moves below the list, as today.

Reading order: Heading, file field, result sentence, warning if the file was changed by hand, note of the file, changes compared with live, what is missing here, values of this environment, then **Use as my draft** and **Cancel**.

Accessible use: The native file field has a visible label. Checking, result and refusal are announced and written as words, never only by colour. After the check the focus goes to the result sentence, after **Use as my draft** to the status of the draft, and after **Cancel** back to **Import version**. The question before replacing is the existing dialog.

Diagram: One Mermaid flowchart: export with its checks, file, import check, result, confirm with the question, draft, publish with origin, and the refusals.

Diagram index: `docs/configuration-guide.md`, "Personal drafts in the disposable host", directly after the existing draft flow. `docs/version-file.md` and `docs/security.md` link to it.

1. **The file** (`services/version_file.py`, new; no I/O). `written(revision, environment)`
   returns the bytes. `read(data)` checks size, JSON, format and checksum and returns
   content, origin and whether it was changed by hand. `fitted(content, live, validator)`
   takes the values of this environment (see [D5](research.md#d5--one-rule-for-what-isnt-available-here)),
   leaves out what isn't offered or allowed here, with one sentence for each, and puts the
   items into live's order with the existing `reconcile`. `portable_digest(configuration)`
   covers the content without layout, schema version and values of the environment.
2. **The draft.** `DraftService` gets `export`, and one `import_file` for check and
   confirm. The check returns the result and stores nothing. The confirm goes through the
   existing commit with the new action `draft.import`. Nothing from the browser or an
   earlier check is trusted: both read and fit the file again, outside the event loop. The
   check returns a digest of its result; a confirm with another result is a conflict.
   `draft.import` always ends an approval. The export writes its record with the existing
   `AuditService`: record, role check, answer. The live host passes its own; the synthetic
   host builds one from its checked sink.
3. **The origin.** `StoredDraft.origin` is kept by saves, **Update draft** and discards of
   one item, and dropped by a load and a whole discard. `publish_reviewed` passes it to
   `publication`, which compares digests and writes `PublicationRecord.origin`.
4. **The API.** `GET /draft/v1/export` and `PUT /draft/v1/import` in the existing router:
   same session, origin, role and recheck as every draft command.
5. **The page.** One new state and one new component. The file field is the one that
   imports dataset cases. Before a check, the page reads `GET /v1/status` as
   Channels does, so that the voices here are known also after a restart.
6. **The publish check.** `validate` also refuses an assignment's input constraints that
   refer to another document, for every new version. Today only the editor page does.

## New lines

Product code without tests and documents. Changed lines count as new.

| File below `code/management/management_app/` | New lines |
| --- | --- |
| `services/version_file.py` (new) | 190 |
| `state/version_transfer.py` (new) | 144 |
| `components/version_import.py` (new) | 85 |
| `services/drafts.py` | 62 |
| `adapters/draft_repository.py` | 21 |
| `api/drafts.py` | 20 |
| `models/configuration.py` | 12 |
| `services/configuration_publication.py` | 12 |
| `pages/releases.py` | 12 |
| `adapters/configuration_repository.py` | 10 |
| `services/revision_changes.py` | 8 |
| `state/release_card.py` | 7 |
| `services/audit.py` | 6 |
| `composition.py` | 12 |
| `api/configuration.py` | 3 |
| `services/configuration_validation.py` | 3 |
| `components/datasets_import.py` | 3 |
| `services/draft_review.py` | 1 |
| **Total** | **611** |

The first design had 590. The independent review added 21. This is a little above the
maintainer's 600, and the approval question says so. If the code would pass 620, work stops and the maintainer decides what to leave out. Each of these could be left out and would
change the spec:

1. The note as a suggestion for the release note (about 15 lines, FR-014).
2. Naming who uses a missing tool or action (about 15 lines, FR-009).
3. Naming which addresses and sign-ins differ, instead of one sentence that the values
   of this environment apply (about 15 lines, FR-008).

## Impact, rollout and recovery

Impact: An editor can take a whole configuration out of an environment, and content from outside can become a draft. Editors can read all of it today, so an export adds convenience, not access; each one is in the audit. Threats and answers: a hostile or huge file (editor only, size limit before parsing, strict model, no duplicate keys, at most the content that an environment can store, same validation as a publish, work outside the event loop); a file that redirects a tool (address and sign-in always from this environment, and the tool must be approved here; input constraints are content, shown in the changes, and can't refer to another document); a secret or personal data in the file (the secret check runs before an export; the record of who published is never read into it; names of addresses and secrets are only fingerprints; the page says what isn't included); markup in names (shown only as text); a stale or repeated confirm (version, live version and operation of the existing commands); a false origin (it is shown as information and decides nothing); content in logs or audit (neither gets text, note or file name). Failure: without the audit log no file. A draft and its audit record are stored in one batch or not at all, and the existing recovery delivers the record later if the log isn't available. No cost change.

Rollout: Active after the merge wherever the v2 console has drafts, which is only `int` with one person and made-up data. No switch of its own (answer Q5). #297 lists what is due before other environments and other people, and this feature's reviews by another person belong there.

Success and failure checks: Exporting the live version twice gives the same bytes, and importing it says that nothing would change. An older version shows the same changes as its comparison with live. Each damaged, too large, newer or hostile file gives one sentence and changes nothing. No file has a secret, a name of an address or secret, a name from the record or the name of a deployed model. Without the editor role both routes refuse without content.

Recovery: An earlier console can't read a draft with an origin, a draft whose history has an import, or a version with an origin, and one such draft stops its whole list of drafts. Before going back, publish or discard every open draft and wait until no audit record is pending. If the live version has an origin, publish once more without one, as for [release notes](../../docs/runbooks/configuration-updates.md#going-back-to-a-console-without-release-notes): live is then readable, and the earlier version stays in the store for a later console. Then revert the change. A wrong import is undone like every draft or publish: discard, or load the earlier version and publish.

Checks: pytest unit, contract and integration tests for file, fitting, draft, publish, audit and refusals; one test that runs the commands of the format document; one keyboard browser journey in both themes; Ruff, Pyright and the other checks of `ci.py check`; `verify_docs.py`; CI. See [quickstart](quickstart.md).

## Constitution Check

Before and after design, no exception is needed:

- **Security (II, VII)**: server checks for role, size, content and secrets; logs and
  audit hold no content.
- **Test first (IX)** and **documents with the code (III)**: each task starts with its
  tests and brings its guides; the diagram comes with the page that it shows.
- **Enhanced track (X)**: this design isn't deferred but reviewed before the approval. An
  independent review agent reviews security and privacy, and the owner accepts its result
  (answer Q5). This follows *One person in `int`*. Reviews by another person stay due
  before other people or environments (#297).
- **Humans decide (XI)**: no product code before the approval.
- **Scope (XIII, XVI)**: no shared asset and no other feature is changed, and nothing is
  added without a use here.
- **Accessible (XVII)**: WCAG 2.2 AA, tested in both themes.
