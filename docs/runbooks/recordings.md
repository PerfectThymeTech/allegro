# Test voice recording operations

Operations owns recording alerts, expiry and recovery. The environment owner approves rollout
and access; Security handles suspected exposure. Use only authorized test actors and synthetic
audio for checks. Never attach audio, peaks, credentials, raw requests, provider errors or
storage paths to an incident. See [policy](../security.md#test-voice-recordings),
[API](../conversation-endpoints.md#test-recordings-v1) and [alerts](monitoring.md#recording-alerts).

## Where it stands

`int` records since 2026-12-29, for one person and with made-up data. The proof of the first successful
sweep (step 3) is in [#267](https://github.com/PerfectThymeTech/allegro/issues/267). A session is recorded
only if the tester switches it on for that session. The first real recording is the check of the rights in step 4
of [Before enabling capture](#before-enabling-capture). To stop recording, set `enabled` to `false`
and deploy: the storage, the hourly sweep and the alerts stay.

Leave all other environments unbound. Verify [the disabled upgrade](../../specs/122-test-voice-recordings/quickstart.md#disabled-increment-fr-002-and-sc-001)
against the unchanged inputs: no new settings, grants, storage, recording alerts, playback
routes or sweep. Reject bad inputs without replacing the working configuration. To undo
this source increment, revert it through review. Check the previous application pair in
reverse upgrade order with the same inputs: legacy status, admission, speech, stop and
cleanup must work without a migration or erasure. Never remove a bound store as rollback.

[#267](https://github.com/PerfectThymeTech/allegro/issues/267) owns activation. Complete
independent application, privacy/security and infrastructure/operations reviews and
resolve findings against the resulting revision before activation or the first affected
live operation, whichever comes first. Require separate authorization for each operation.
Pushing to `main` triggers image publication: block merge unless the release owner verifies
prevention or publication prerequisites, including #196, are met. Do not reuse the old pair.

## Before enabling capture

1. Review the `int` [environment binding](../environments.md#test-recording-binding), the
   [image pins](image-publishing.md) and the protected [Terraform plan](terraform-delivery.md).
   Do not apply from a feature branch. Confirm the account name is available, the subscription
   and region match, and the plan neither replaces existing storage nor moves data. Confirm
   private endpoint addresses, DNS zone, custom-role quota and role assignment permissions.
   Budget for [five slots, storage, audit and logs](../capacity.md); check alert receivers
   and workspace ingestion headroom.
2. Roll out readers before writers. Both revisions must understand the permit and `ready`
   extension before issuing recording tickets. Start with capture disabled, reviewed settings,
   management v1 readers, expiry and audit working. Do not roll out a new media version while
   only v1 readers exist. Both images must contain #521, so that testers can play and delete what
   they record. For the [recorded calls of simulated callers](https://github.com/PerfectThymeTech/allegro/issues/549),
   deploy the console first and the runtime second. The console before that feature refuses the new field in the
   runtime's status, so in the other order its status page and the recording choice in Test Lab fail until
   it is updated. On the [way back](image-publishing.md#roll-back), both apps go back together.
3. From the approved environment verify private Blob resolution and TLS, deny public and key
   access and inspect effective grants including inheritance: the runtime has only `add/action`,
   management only read/list/delete, and neither identity can mint delegation keys. Wait for role
   propagation. Require the deployed settings, `recording-storage`, image and revision checks, a
   successful sweep and action-group delivery. A mock plan proves none of these. Create no objects
   by hand below `v1/`: without valid metadata they make every sweep fail.
4. Only after approval, enable `int` availability, for one person at first. The first real recording
   is the check that the runtime can create and extend one: record a short session, play it, jump,
   delete it and reload. If the page doesn't find it and the runtime reports `storage_unavailable`,
   set `enabled` to false again and restore `write` for the runtime in `recordings.tf` through
   review. Then check opt-out, a single explicit opt-in, peaks, deletion and the audit trail.
   Qualify SC-003 and SC-004 after deployment. Stop on drift, unauthorized access, missing audit,
   call regression or expiry failure.
5. Before anybody else gets access, confirm that the runtime can't overwrite. The storage is
   private, so do this from inside the network. As the runtime, create an append blob **outside**
   `v1/` with `If-None-Match: *`, append to it, and confirm that creating it again without that
   condition is refused. Then delete it with the identity of the console, because the sweep looks
   only below `v1/`. Also check foreign denial with a second tester.

## Deletion requests

- Verify the environment and requester through the authenticated application. Do not accept
  a supplied owner key or act as the user. The Test page owner or run starter stops capture,
  waits for finalization and calls `DELETE /v1/recordings/{id}`. Failed and incomplete objects
  are eligible too. `404` alone does not prove erasure: it also protects active or foreign
  recordings. Confirm `204`, successful audit, subsequent not-found and absence in the
  authorized metadata inventory. Never download media to check removal.
- For a call or run of simulated callers, the starter selects **Delete recordings** next to its result.
  The page calls `DELETE /v1/recordings/runs/{runId}`. The console refuses this with `409` while the call
  or run goes on and until 60 seconds after its end, so all writers are done. On `202` retry as that same
  actor with backoff. Verification must finish before removal. Each request processes at most
  256 members within 30 seconds. Track progress by run reference and the one owner audit;
  no new run ID or client cursor. A restart resumes from the durable checkpoint. If expiry
  or individual deletion removes the last unverified member, deletion still starts at the
  beginning of the run. Only an empty listing from the beginning confirms erasure. On `409`
  wait until a minute after the end, then check version conflicts. On `503` follow reconciliation below.
  Require `204`, empty prefix and completed count before declaring success. Never reuse a run ID.
  Send no query or body: each invalid owner request returns `400` and records a separate
  failure with zero deletions, leaving the pending or completed run audit unchanged.
- No conversation deletion is implied. Dataset copies, if added by #158, have independent
  deletion obligations. Route those requests separately.

## Expiry and reconciliation

Access ends at UTC start plus 30 days. Azure lifecycle deletes append blobs by **creation**
age, asynchronously. Bound management independently lists metadata at startup and hourly even with
capture off (256 per page, 50-minute pass, resume at the last completed page). It conditionally
removes expired objects using a system audit. Compare the oldest start and remaining count
with sweep results and Azure `StorageDelete` diagnostics; distinguish service lifecycle actions
from owner and system requests. Investigate malformed objects even when the rest of a sweep
succeeds. Escalate overdue objects immediately to Operations and any risk of surviving day 31
to Security. Verify zero remaining by day 31. Never reset timestamps to clear an alert.

On audit outage, check Cosmos availability, throttling, identity and latency. Use restricted
`call-audit` access to reconcile by correlation ID, actor key, target, UTC time and outcome
before the one-day TTL. A reserved attempt does not prove playback completed. Compare stream
interruption events, deletion diagnostics and object existence; keep unconfirmed outcomes
pending and escalate rather than fabricating success. Never replay a mutation just to repair
audit. Recording audit reads use the account's Strong consistency. A resumed run checks
the pending ID and Blob ETag against storage and conditionally confirms the audit ETag
before retrying removal. A competing writer stops the batch; an unconfirmed checkpoint
returns `503`. Retry as the same owner; never clear a checkpoint by hand. Pending run
state expires at most 31 days after the first request, not 31 days after the last retry.
`lastProgressMs` is the UTC time in milliseconds of reservation or the last confirmed
checkpoint/count change. Older items without it use the original audit timestamp.
The periodic check reads only; it never resumes deletion or extends retention. Use the
owner retry procedure above even if the most recent request is no longer in the log window.

## Failure and rollback

For capture failure check worker saturation, encoder errors, DNS, identity grants, latency
and throttling. The runtime repeats a failed write by itself for up to 30 seconds, and its
condition makes that safe. A storage timeout can still mean that the last append committed:
never repeat a write by hand. A prefix may remain playable. After 600 seconds plus 15 seconds for finalization, a stale open object
is treated as incomplete or failed. Preserve evidence and investigate; do not merge tracks,
overwrite the object or restart capture mid-call.

On a privacy incident restrict affected access and notify Security immediately. For rollback,
stop issuing recording requests, set `enabled` false **without removing the binding**, drain
sessions and finalizers, then verify new requests cannot record. Keep compatible readers,
private networking, lifecycle, sweep, audit and alerts until all media has expired or been
erased. Repair drift with a reviewed plan, never public fallback, restored deleted data or
an older incompatible image. Repeat the preflight and obtain approval before re-enabling.
