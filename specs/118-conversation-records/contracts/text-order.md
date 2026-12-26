# Internal text order contract

This is runtime-only metadata. Neither the public 1.0.0 projection nor the
chat request, stream, error or completion contract changes.

Compatibility: missing order fields are valid older data and existing callers see no change, but older strict readers cannot read documents that carry the new fields, so they are drained before recording is enabled.

**Off mode:** no new admission order, saved order, goodbye marker or
projection call. A normal conditional save of extended history preserves
its existing markers. Keep the same caller-visible result, history writes,
replay protection and expiry policy. The following rules govern enabled
metadata recording; independent test audio never opts into this contract.

1. **Admission.** In the existing conditional reservation, order text
   admissions by opaque conversation key. Carry the bounded predecessor
   information through release to cover failures and disconnects that
   never save history. Keep it only for the pending-work window (20 s queue
   plus 2 s dispatch from release), pruning on authority updates. Never
   treat a reservation as evidence of a record commit. No extra writes,
   new identity, change to replay protection, slot limit or 128 KiB ceiling.
   Missing legacy fields mean no prior tracked order. If ordering cannot
   fit, preserve chat and fail closed for recording, not by silently
   forgetting an outstanding predecessor.
2. **History.** In the existing conditional version-2 save, persist only
   bounded order metadata and the first successful goodbye order. Carry
   that marker forward even for subsequent successful turns. Absent fields
   are valid legacy history. No inference from entries, new content, extra
   save, change to 30-day TTL, condensation policy or 512 KiB limit.
3. **Proof.** Immediately enqueue running. For an uncertain version, use
   a partition-scoped primary read of the conversation id comparing the
   loaded ETag and returning only freshness and order information. Use the
   owner key only to address history; never put it, history, an ETag or a
   permit into a record, event or metric. A successful conditional save
   also proves its predecessor. Check positive record expiry first.
   A proven post-goodbye turn counts late once even if the record is
   still active. No rows, checkpoint, reopen, replacement or TTL refresh.
4. **Barrier.** Track completed contributions, not just admissions or
   running writes, with bounded private evidence in the record. Before
   goodbye require proof of all pending predecessors, including delayed
   unsaved failures. On a gap use the existing single off-path recheck
   within the same two seconds, not an extra worker, retry loop or receipt.
   Preserve cumulative evidence exactly once. Conditional conflict must
   not overwrite a newer version. Never modify a committed goodbye, even
   for earlier events. Its reply time is the end; its commit starts the
   last TTL. Unprovable ordering or freshness is one unresolved loss,
   not a guessed late/missing turn, backfill or unsafe final. Keep all
   existing row, byte, rate, visibility, retry and queue limits.
5. **Deployment.** Deploy the projection and compatible readers before
   enabling writes. Verify primary semantics, cost and failure isolation
   in Azure before release. Drain incompatible replicas before switching
   formats; do not run strict old readers against extended documents.
