# Implementation plan: one personal Console draft

**Branch**: `copilot/feature-console-v2-per-user-drafts` | **Issue**: #129 | [Specification](spec.md)

## Summary

Keep one versioned working copy across Community and Agent and Settings.
Save only the edited section. Derive counts, review and change markers from the
same comparison with the immutable base. Update against live before publishing
through the existing validator and conditional transaction. No Releases pages,
approval role, draft testing, runtime changes or activation.

## Technical Context

Python 3.15, Reflex, existing FastAPI management boundary, pytest and Playwright.
The first merge exercises the full owner journey only in the owned test host.
Use a local store and the existing Cosmos container double with synthetic
records, clock, revocable authority and audit sink. Reopen the same test store
across sessions; destroy it at teardown. No Azure client, real draft data,
live entitlement or retention provider, schema migration or new dependency.

```mermaid
flowchart LR
  Editors[Both editors and shell] --> Guard[Current entitlement and session]
  Guard --> Draft[Owner draft service]
  Draft --> Compare[Base vs saved vs live]
  Draft --> Store[Synthetic configuration partition]
  Draft --> Publish[Existing validation and publication]
  Maintenance[Default prompt maintenance] --> Publish
  Publish --> Store
  Store -->|Committed metadata only| Audit[Existing audit service]
```

## Constitution Check

**Enhanced (v7 X):** prompts and settings become durable sensitive management
data. The existing Azure boundary and editor roles are constraints, not evidence
of approval. [Research](research.md) explains the choices. After design:

| Risk | Control, failure and recovery |
| --- | --- |
| Cross-owner reads, forged edits, retained sessions | Bind requests to the authenticated actor and deployment, require current entitlement and CSRF on mutations. Deny by default, clear stale displays, never return peer documents. No browser persistence. |
| Lost updates, failed publication, duplicate attempts | [Data model](data-model.md) binds the reviewed versions and commits changes with recovery metadata. Reject stale writes, reload after uncertainty and retry audit only on committed work. |
| Leakage or over-retention | Preserve private networking, managed identity, encryption, residency and audit restrictions. Enforce the absolute deadline even while physical expiry is pending. Reject unknown policy or malformed records. |
| Load and cost | One working copy per editor and bounded metadata per action. Point reads for counts; project only indexed target metadata for overlaps, scoped to the partition, with page/time limits. No polling. Bound payload and batch bytes including receipts; reject excess before writes. Treat warning lookup failure as advisory. |

### Isolation and review checkpoints

Only the test host constructs the matched editor, API and repository set.
Keep the shipped frontend export, server composition and maintenance entry
point on their existing paths, including with the v2 shell. No setting, request,
role, URL or stored marker can opt in. Never attach draft support to live
resources. A partial test binding fails before use, not back to unguarded
publication. See the [shared writer protocol](data-model.md#shared-publication-marker).

**Intent proposal (X–XI):** the disabled increment qualifies for consideration
because only the disposable test host can exercise it. Shipped entry points
cannot opt in and reverting the revision requires no live migration or cleanup.
The [activation handoff (#298)](https://github.com/PerfectThymeTech/allegro/issues/298)
is open under #129. It grants no approval. The three independent design reviews
below remain due before intent unless explicitly deferred with human approval
of this synthetic-only increment.
Stop if isolation or reversibility becomes uncertain or a live effect appears;
require evidence, independent review and renewed approval before proceeding.

| Independent owner | Evidence required on the resulting revision if deferred |
| --- | --- |
| Identity/security | Authoritative immediate revocation including open sessions, actor/tenant/environment isolation, denial of runtime and tester reads, no privilege expansion |
| Data/privacy | Applicable approved lifetime, deletion including overlap metadata, backup/residency treatment, audit minimization, retention and recovery |
| Management/platform | Atomicity across every writer including default prompt maintenance, marker initialization and mixed-version exclusion, rollback, bounded cost, capacity and monitoring |

The Console drafts owner keeps #298 open after merge. If deferred, each
independent owner must review the resulting design **before first activation
or any affected live operation, whichever comes first**, including live
planning, provisioning, deployment or qualification. By that same deadline,
the drafts owner must link each reviewer, exact resulting revision, decision,
non-sensitive evidence and blocker resolution in #298. Reassess on changes.

**Before merge (IX, SC-001–003/005):** the drafts owner must attach results
for the exact candidate to PR #290 or the [ledger](gates.md). T005/T009 must
prove [shared-writer safety](quickstart.md#maintenance-races) in both commit
orders. T013 must prove [disabled parity](quickstart.md#disabled-parity-matrix)
by default and in every environment through upgrade and rollback, including
invalid settings, zero extra operations and verified fixture teardown. Block
on drift, missing tests or new effects. Neither this proof nor CI, independent
code and spec reviews or publication controls (XIV–XV) can be deferred.

**Before exposure (#298 only):** the drafts owner links the parity and rollback
results, separate approval for any live binding, and evidence of conflict handling,
content-free logs and recovery without lost edits. Qualify representative reads/counts
(proposed p95 ≤300 ms), overlap query cost, partition capacity, bounded retries,
monitoring and recovery. Verify actual isolation, expiry including backups,
revocation and WCAG 2.2 AA. The environment owner separately authorizes the
exact release, environment and audience. No simulation authorizes live work.

## Project Structure

Under `code/management/management_app/`, put the [contract](contracts/drafts.md)
in `api/`, comparison and commands in `services/`, conditional writes in
`adapters/`, and reuse `state/`, `components/frame.py` and shared controls.
Exercise through `code/management/tests/` and document editing, boundaries
and recovery in `docs/` alongside implementation.
