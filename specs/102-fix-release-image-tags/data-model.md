# Publication state

## Offline projection

For [O1–O3](spec.md#offline-increment-boundary) use only synthetic package
and version tuples, attempt labels A/B, acknowledgement events and a
dispatch trace in one process. Project `Destination.key` by tuple equality,
not by commit. Assume all non-claim checks passed. Reproduce `Pair.ready`
only after both acknowledgements for this attempt, runtime then management.
Retain claims across simulated attempts even on lost acknowledgement;
discard everything between cases. A missing-tag observation changes
nothing. No persistent schema, clock, decision or clearance in this model.

## Parent state

**Proposed, not provisioned.** Azure platform owns journal storage and
restore; release engineering owns recovery; security reviews federation.
The existing workflow and manual repair path remain capable of writes, so
this model does not establish an enforced hold. Until the protected hold and
cutover are proven, publication and repair remain prohibited and interim
recovery is read-only. GHCR tags and the destination journal survive the job.
The journal answers whether another write is safe; the
registry answers what is present. Neither the job summary nor the expiring
provenance artifact is a lock. Keep the following run-local values:

| Entity | Fields and invariants |
| --- | --- |
| Run | `ref` is the full event ref, `commit` is 40 lowercase hex digits, `mode` is `commit` or `release`. A release has exactly one `version` matching `v[0-9]+\.[0-9]+\.[0-9]+`. Group keys use the same commit and version as the tags. |
| Image | `name` is `runtime` or `management`, `repository` is `ghcr.io/perfectthymetech/allegro/` plus that name. |
| Candidate | One `image`, `source` tag `sha-<commit>`, `digest` (`sha256:` and 64 lowercase hex digits), `destination` tag equal to the run version, `lookup` result, `scan` result and `blockers`. Freeze each digest at preflight. Never substitute the other image's digest. |
| Pair | `candidates` contains both images exactly once for the same run. `ready` only if both sources are resolved, both versions absent, both scans clean and both claims acknowledged for this run. An unknown value never counts as a pass. |
| Outcome | Per image: `expected` digest, `write` status (`not attempted`, `absent`, `written`, `unknown`), `verified` status and `observed` digest when available. A matching digest alone does not establish anonymous pullability. |

## Persistent evidence

| Record | Key and contents | Authority |
| --- | --- | --- |
| Destination | `key`: SHA-256 of canonical UTF-8 `host/path:tag`. Compare the stored tuple, not only the hash. | Fixed registry host, allowlisted package and exact validated tag. No commit/run component in a **version** key. Distinct packages and versions remain independent. |
| Claim | `slot`: destination partition and fixed-width generation starting at 1. `identity`: schema/epoch, original tuple, unpredictable attempt ID, commit, run ID and attempt, image, operation and service timestamp. `expected`: frozen manifest SHA-256 for version/repair; scanned config SHA-256 and build reference for commit. Never assume the config hash is the manifest hash. | Trusted publishers may read and insert claims only. No upsert, renewal, reuse, delete or expiry; publishers cannot clear or otherwise resolve uncertainty. Only an acknowledged new insert allows its still-running owner to dispatch once. |
| Decision | `binding`: separate table, same partition and generation, exact attempt ID, epoch and expected evidence. `disposition`: `taken` or `cleared`. `audit`: observed digest if present, immutable incident/evidence reference, reviewer and deciding actor IDs, reason code and service time. | Separately authenticated maintainer appends one decision after independent registry-owner evidence. No publisher may append or alter decisions. No free text, credentials, customer data or body dumps. One decision per generation; a stale decision never covers a later claim. |

**Effective state, not a mutable flag:** a claim blocks forever unless the
matching generation is cleared. A verified matching registry observation
settles it as taken, not free; the existing claim still blocks even if that
tag later disappears. A differing observation is a conflict. `unknown` is
the default after crash, signal, timeout, lost local confirmation or lost
response. `not attempted` describes the job's actions, not permission for
a successor to reuse a reserved slot. See [journal protocol](contracts/publication.md#destination-journal).

## Transitions

Both modes use the [same checks](contracts/publication.md#shared-publication-checks).
Only a conclusive absence counts as free. For a release, `Candidate.lookup`
distinguishes absent, present and inconclusive. `Candidate.scan` distinguishes
clean, blocked, incomplete and not run. Store only safe categories in
`Candidate.blockers`, never matched values or raw reports.

1. Waiting → admitted under commit group → classified. A displaced waiter
   exits without touching tags. Each commit job independently requires
   an unheld destination and conclusive absence before building, then
   provenance, a clean local scan and an exclusive claim before pushing.
2. Release mode → admitted under version group → resolving → scanning →
   eligible → reserving → ready. Record both expected digests before
   reserving runtime, then management. Enter `ready` only after both
   claims are acknowledged for this attempt. Any failed, partial or
   uncertain reservation leads to `blocked`, terminal with zero tag writes.
   Reconcile any existing claim; no cross-package transaction is assumed.
3. Ready → writing → verifying for each image. Verified means anonymous
   config/layer validation including ordered DiffIDs and
   `observed version = current commit digest = preflight digest`.
   Only two verified outcomes constitute success.
4. On error stop writing, reconcile attempted writes by reading the registry
   and record both outcomes. A timeout may leave state unknown, not absent.
   A known write followed by any failure is partial, even if both tags exist.
   No transition from failure back to writing in this run.
5. A new release starts from fresh reads. An existing version or active
   claim blocks it, even if the earlier job released its concurrency group.
   [Repair](contracts/publication.md#partial-publication) uses the failed
   run's evidence, not the current target of a moved Git tag. The same
   claim protocol covers the missing destination; the verified sibling
   is read-only.
