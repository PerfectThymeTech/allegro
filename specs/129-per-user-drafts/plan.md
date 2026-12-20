# Implementation plan: one personal Console draft

**Branch**: `copilot/feature-console-v2-per-user-drafts` | **Issue**: #129 | [Specification](spec.md)

## Summary

Keep one versioned working copy across Community and Agent and Settings.
Save only the edited section. Derive counts, review and change markers from the
same comparison with the immutable base. Update against live before publishing
through the existing validator and conditional transaction. No Releases pages,
approval role, draft testing, runtime changes or activation.

## Technical Context

Python 3.15, Reflex, existing FastAPI management boundary, async Cosmos
adapter and local equivalent. Use existing locks, pytest and Playwright.
No new service, permissions, identity, infrastructure or dependency.

```mermaid
flowchart LR
  Editors[Both editors and shell] --> Guard[Current entitlement and session]
  Guard --> Draft[Owner draft service]
  Draft --> Compare[Base vs saved vs live]
  Draft --> Store[Private configuration partition]
  Draft --> Publish[Existing validation and publication]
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

**Before intent:** independent identity/security and data/privacy owners must
review revocation, storage, retention and audit recovery; management/platform
owners review transactional safety, readiness and cost. Record decisions and
revision in [gates.md](gates.md). Evidence outstanding; no deferral requested.
Stop and return for review for any new grant, storage boundary or live effect.

**Before merge:** use [quickstart](quickstart.md) for IX and SC-001–005.
Only the owned synthetic fixture injects the capability; no shipped switch,
route registration, client creation or background job. Compare defaults and
every environment against the base, including invalid settings, upgrade and
rollback. Revert the application revision to undo this increment; there is
no live migration or cleanup. Retain all CI, independent PR reviews and
publication controls (XIV–XV). No call path, model, IaC or scale target changes.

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
