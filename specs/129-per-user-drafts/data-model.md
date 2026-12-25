# Draft state and transitions

All records are server-owned. Use versioned types and disjoint IDs in the
synthetic management partition only. Reject unknown types, scope mismatches,
duplicate keys, secrets, invalid shapes and oversized operations before commit.

Integrity: every draft mutation checks the owner version, entitlement and publication marker, then commits the draft and its receipt in one conditional batch, so a refused operation writes nothing.

Transition: absent, saved, updated against live, then published or discarded; no existing record is migrated, because the types exist only in new disposable partitions.

| Record | Fields and invariants |
| --- | --- |
| Draft | One deterministic key per environment, tenant and stable actor ID. Store immutable base revision ID and active ETag at capture, editable graph including conversation settings, target stamps, created time, absolute expiry and item ETag. Never use a display name, tab or email as the key. |
| Change | Derived by comparing base and saved values. Key = kind plus stable item ID or settings path. Include add/edit/remove, title, summary, before/after, accessible label, actor and UTC last edit. Preserve stamps for unchanged differences; drop reverted ones. Persist only stamps and overlap keys alongside the graph, not a second copy of the diff. |
| Command receipt | Unique operation ID bound to actor and expected version; fixed action, UTC time, outcome, correlation and revision reference. No values, names or free text. Limit to existing audit retention. Use the committed revision for publication audit. |

**First save and races.** Load the live revision and owner version together for
editing. An absent draft requires create-only, never upsert. Bind even an empty
view to a short-lived server-issued version: rotate the owner's version on
each mutation, retaining only an opaque concurrency marker after deletion until
previous empty views expire. Reject expired tokens, never refresh stale inputs
automatically. This is not a draft inactivity timeout. Check the version in the
same batch as the write. This owner version is separate from the shared marker.

## Shared publication marker

The enabled store owns one marker per configuration partition, not per user
or process. Its **revision ID** identifies the immutable active revision; its
**ETag** protects the marker itself, never replacing the active `If-Match`.
All repository instances for that store must participate, including the
configuration API, reviewed draft publish and default prompt maintenance.
Disabled repositories follow the original code path without even probing for
a marker. Never mix guarded and unguarded writers on an enabled store.

1. **Initialize once.** In a new synthetic store create the marker with the
   initial revision, pointer and authority in one create-only batch. For an
   existing synthetic baseline, keep writers closed, seed once from verified
   active, reread and verify the pair before admitting writers. A concurrent
   initializer must verify the winner, never overwrite it. A missing, malformed
   or inconsistent marker after initialization blocks writes; never lazily
   repair or fall back. No live bootstrap or backfill.
2. **Check and commit.** Read marker then active, verify revision identity and
   exact expected active ETag. In the same partition batch, conditionally
   replace the marker using its observed ETag. First save and update keep
   the revision ID unchanged, rotate the marker ETag and atomically check
   owner state and write draft plus receipt. They never write active.
   Every publisher instead sets the new revision ID with the existing
   conditional pointer, authority and revision writes. Only a reviewed draft
   publish consumes a draft. Local storage uses the same rules under one lock.
3. **Race.** Two commands that observed the same marker cannot both commit.
   If maintenance wins, reject the stale save/update, preserve prior work and
   reload before retrying. If the draft wins, reject stale maintenance and
   require a fresh read and recomputation. A later publish may make a saved
   draft outdated but never clears it. Return conflict (409 to editors,
   `configuration_conflict` to maintenance), with no partial writes or success
   audit for the loser. Never silently retry a marker or live mismatch.

## Draft update and publication

**Compare and update.** Normalize defaults without flattening explicit overrides.
Use Agent, Community, Handover (edge identity), Tool and Channel (including
shared voice). Compare named fields, not list positions; treat an ordered value
without stable subkeys as one field. For each field, including absence:

| Mine, live relative to base | Result |
| --- | --- |
| Mine unchanged or mine equals live | Take live, no difference |
| Only mine changed | Keep mine |
| Divergent edits, competing adds or deletion versus edit | Require mine/live choice; resolve a deletion against the whole affected item |

Recompute on the server, reject incomplete or extra choices, validate references
and write the result against the new base only if both versions still match.
Keep publish-only validation separate. A confirmed single discard restores only
that key to base; reject dangling references rather than silently removing
dependent work. Cancel is read-only. Whole discard or last difference removed
deletes the working copy. Recompute remaining TTL from the original deadline
on replacement; deny expired reads and writes even before Cosmos cleanup.

**Publication and recovery.** In one batch create the numbered revision,
conditionally replace active and security authority, advance the version markers,
record the operation and conditionally delete the exact draft. Keep existing
authority-only retry bounds. Failure rolls everything back. Local storage must
provide equivalent atomicity. After a lost response resolve by operation ID;
never repeat a mutation on an unknown outcome. Append audit from the committed
receipt or `recover_publication` using stable IDs. Recover pending actions in
bounded batches on subsequent use by their owner, including after discard. In
the synthetic host only, the host recovery below also delivers them without
readers. Preserve original audit deadlines on replay, acknowledge
only verified appends and alert on backlog or mismatched duplicates. Never
modify a draft during recovery.

## Synthetic attribution recovery

FR-009 adds four host-only metadata structures and reads to the synthetic
partition and no new record type. See the [plan](plan.md#fr-009-synthetic-attribution-recovery)
for timing. Only the in-process draft fixtures run the recovery task, on the
loop that runs their scenario or app: the recovery fixtures run the full
schedule, and `draft_api` runs only teardown. The browser host never does. One
injected clock, shared with the repository, drives the schedule, timeouts and
cutoff.

- **Pending index.** For each owner digest, the partition records each
  unacknowledged receipt's operation ID and audit deadline, under the batch
  lock. Entries at or past their deadline are pruned and never counted. Only
  the host task reads the index across owners, as a snapshot of at most 24 IDs
  ordered by `(deadline, operation ID)`. It never returns the index to a
  request.
- **Admission count.** The partition counts the unexpired entries across
  owners, under the same lock. One shared pre-commit check, called by every
  batch implementation (the partition's and the `ContainerDouble` test
  double's) after its preconditions pass, refuses a batch that would create a
  new receipt while the count is 24 or more. It raises a typed capacity error
  before any write. The publish wrapper and both draft repository handlers,
  for publish and for commits, re-raise that error unchanged before any
  recheck or reconciliation ([answer Q2 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581)). Other batches are
  unaffected.
- **Host-scoped receipt read.** This read checks the receipt's ID, operation,
  outcome, retention and deadline, exactly as the owner's read does. It binds
  the receipt to its owner and actor without a session: `stored.owner` must
  equal `owner_key` of the host's environment reference, the host's tenant and
  `receipt.actor_ref`, and the index entry's owner digest must equal
  `stored.owner` ([answer Q1 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581)). A mismatch is a `conflict` and is
  never acknowledged. The read returns metadata only and never reads a draft,
  marker or view.
- **Revision metadata read.** For a publish, a host-only read returns only the
  committed revision's `id`, `createdAt` and `createdBy`, the fields the
  publish record uses. It never fetches or validates a configuration graph.
  It fails closed: anything other than a committed revision with those three
  valid fields yields no metadata, which the attempt treats as `conflict`.

An attempt starts only when `floor(deadline) − now ≥ 2 s`, because the store
rejects a receipt once `int(now) >= int(deadline)`. A receipt counts as
**delivered** only when its whole attempt completes within 2 s: the receipt
read, the revision metadata read for a publish, the append with the exact
identity, and the acknowledgement conditional on its ETag. An exact existing
record also counts: its receipt is acknowledged without a second write. An
append whose acknowledgement fails or times out stays pending.
Acknowledgement keeps the remaining TTL. A mismatch emits `conflict` and stays
pending until its deadline, as today.

Alert reasons are fixed:

- existing, unchanged: `pending` and `conflict` per receipt, `backlog` per
  owner recovery and `denied` per draft request refused with 401 or 403;
- per refused mutation: `overload`;
- per pass: `overrun`, `at_risk` and `unavailable`;
- at teardown: `teardown_clean`, `teardown_pending` and `teardown_unknown`.

An alert carries at most a count from 0 to 24. It never carries content, an
actor, owner or operation ID.
