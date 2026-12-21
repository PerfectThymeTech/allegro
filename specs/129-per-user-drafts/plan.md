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

**Before intent (X–XI):** independent decisions on the proposed design are
required unless a human explicitly defers the following reviews with bounded
intent approval. Only the isolated, reversible increment is a candidate.
The [ledger](gates.md) records the missing activation handoff. No exception
is in force. If isolation or rollback is uncertain, stop affected work;
require evidence closing the gap, independent review and renewed approval.

| Independent owner | Evidence required on the resulting revision if deferred |
| --- | --- |
| Identity/security | Authoritative immediate revocation including open sessions, role and owner isolation, denial of runtime and tester reads, no privilege expansion |
| Data/privacy | Applicable approved lifetime, deletion including overlap metadata, backup/residency treatment, audit minimization, retention and recovery |
| Management/platform | Atomicity across every writer, safe initialization and mixed-version exclusion, rollback, bounded cost, capacity and monitoring |

The Console draft owner must link a draft-specific activation issue and
record each decision and resolution **before first activation or any affected
live operation, whichever comes first**, including live planning, provisioning,
deployment or qualification. The environment owner separately authorizes
the exact revision, environment and audience. No such work is part of #129.

**Before merge:** the feature owner must supply the [parity evidence](quickstart.md)
for IX and SC-001–003/005. Undo by reverting the application revision; no live
cleanup. Block on drift, missing tests or new effects. No deferral of CI,
independent code and spec reviews, or publication controls (XIV–XV).

**Before activation:** separate human authorization and reviewed live bindings
are required. The feature owner must qualify representative reads/counts
(proposed p95 ≤300 ms), overlap query cost, partition capacity, bounded retries,
monitoring and recovery. Verify actual isolation, expiry including backups,
revocation and WCAG 2.2 AA. Do not equate simulations with live proof.

## Project Structure

Under `code/management/management_app/`, put the [contract](contracts/drafts.md)
in `api/`, comparison and commands in `services/`, conditional writes in
`adapters/`, and reuse `state/`, `components/frame.py` and shared controls.
Exercise through `code/management/tests/` and document editing, boundaries
and recovery in `docs/` alongside implementation.
