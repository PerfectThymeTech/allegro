# Design decisions: test voice recordings

For [#122](https://github.com/PerfectThymeTech/allegro/issues/122). The dated
answers in [the spec](spec.md) decide policy. These choices implement it; they are not
approval to deploy, a jurisdictional review or measured results.

## Keep the initial upgrade unbound

**Decision.** Preserve the whole `int` input from `main` and leave recording
off everywhere. [#267](https://github.com/PerfectThymeTech/allegro/issues/267)
owns activation. The previously verified image pair predates the audit,
erasure and alert fixes, so it cannot qualify an enabled deployment.

**Why.** An explicit false flag on a bound store preserves readers and cleanup
for rollback, but still creates infrastructure, grants and monitoring
([mock plan](../../code/infra/terraform/app_environment/tests/composition.tftest.hcl)).
It would also change the reviewed management settings. Omitting the binding
avoids those effects on the current unbound baseline. Never remove an
existing live binding as a way to stop capture.

## Review timing for the disabled increment

**Decision proposed under [#270](https://github.com/PerfectThymeTech/allegro/pull/270).**
Defer only the three domain design reviews in [the ledger](gates.md#disabled-increment-review-proposal),
subject to explicit human approval and proof before merge. Retain Enhanced
analysis: unintended capture exposes private audio, a stale binding can
grant access or incur costs, and a mixed-version rollback can break status
or calls. Exercise the unbound baseline, reject bad inputs before rollout,
compare dependency effects and restore the prior application pair in tests.
No data should exist to migrate or erase.

**Why.** The [image workflow](../../.github/workflows/images.yml) runs on a
`main` push independently of the capture flag. Keeping pins unchanged does
not prevent registry writes. Require verified isolation before merge, or
complete the reviews, clear #196 and obtain separate authorization before
any publication-triggering merge. Moving the review deadline cannot waive
these controls or qualify an image.

## Collect at the voice wire, not at the model

**Decision.** Put the recorder behind a small session port in the voice backend.
Take accepted input at `wire.audio.input` and output immediately after successful
`socket.send_bytes` in `code/backend/src/caller_runtime/api/voice.py`. Start the
clock when the writer sends `ready`. Retain frame timing as well as audio.

**Why.** The [voice protocol](../../docs/conversation-endpoints.md) already
transports mono little-endian PCM16 at 24 kHz. Input can be credited during a
goodbye even though it isn't forwarded. Playback can be queued, interrupted,
discarded as stale or muted locally. Neither a model delta nor `audio.played`
proves what was sent. Capturing in the browser or the management relay misses
other authorized clients. A separate recording service would add a network hop
and a new failure domain for five slots.

## Separate availability, authority and consent

**Decision.** Advertise availability through the workload-authenticated status
contract. Extend the existing single-use permit only for explicit requests.
Derive origin and owner on the trusted side; never accept a browser-selected
source or run. Validate the combination again at the backend. Keep legacy
tickets and `ready` byte-shape compatible.

**Why.** `StartPermit` in both applications rejects unknown fields. Both
`adapters/test_session_client.py` and `components/live_audio_js.py` check exact
ready keys. An unconditional field breaks old clients. A management-only switch
can't govern the backend, and `CALLER_MODE=live` describes deployed **test**
apps too, not production provenance. A signed request is not a substitute for
the backend's independent environment and test-path checks.

## Keep sample-accurate seeks without a permanent mix

**Decision.** Store independently DEFLATE-compressed PCM tracks (Python `zlib`,
level 1, separate streams per five seconds), with integer offsets and peaks.
Return a virtual mono PCM WAV for exactly the requested suffix, mixing on read.
Use the [v1 media layout](contracts/media.md) as a versioned exchange artifact,
with golden vectors shared between independent builds.

**Why.** Lossless decoding preserves interruption timing and peak values.
One track is at most 28,800,000 raw bytes at 600 seconds. A 28 MiB compressed
limit per track even allows small expansion on noise; enforce it independently
of the time bound. Silence compresses well; do not assume a compression ratio.
WAV has a fixed header and two bytes per sample, so a byte range maps directly
to bounded reads, even for mixed audio. Stored WAV alone isn't compressed.
Opus would save space but needs native codec deployment, pre-skip, seek and
resampling rules. Three pre-rendered files complicate deletion and cannot
provide arbitrary offset headers as-is. No new codec packages or subprocesses.

## One object, one owner, no surviving sidecars

**Decision.** Use a dedicated regional Azure StorageV2 account with one private
container. The recording capability owns a published append-blob format, not
either app's private database. The producer can create/append, the consumer
can read/list/delete. Use the async Azure Blob SDK with the existing managed
identities. Pin and lock a reviewed release in both projects after checking
the mirror, advisory database, Python 3.15 support and image builds.

**Why.** [Append Block](https://learn.microsoft.com/en-us/rest/api/storageservices/append-block)
requires an existing object, supports position conditions and commits one
whole block. A write-only producer can stop on an ambiguous result instead of
reading back or duplicating audio. Keeping the seek index in each commit lets
a reader recover the last complete prefix after a crash. Separate chunks or
metadata blobs could reappear after deletion. A final whole-call upload loses
the prefix on failure. The Terraform state account, backed-up Cosmos history
and browser storage have the wrong isolation or erasure semantics.

## Expiry is not a storage timer

**Decision.** Deny reads at start + 30 days, use an append-blob
[creation-age rule](https://learn.microsoft.com/en-us/azure/storage/blobs/lifecycle-management-policy-structure)
at 30 days, and run a paged hourly expiry sweep in management. Keep the store,
deletion paths and sweep when capture is disabled. Disable blob and container
soft delete (zero recovery window), versioning, snapshots and backups for
this store. No content recovery after erasure.

**Why.** [Policy execution](https://learn.microsoft.com/en-us/azure/storage/blobs/lifecycle-management-overview)
is periodic and duration depends on load. Creation can lag `ready` and last
modification moves on each append. Neither alone establishes SC-005. Monitor
oldest overdue object and sweep progress, including an empty account.
[Lifecycle summaries](https://learn.microsoft.com/en-us/azure/storage/blobs/lifecycle-management-policy-monitor)
are aggregate, not per-object audit: collect deletion diagnostics as well.
Retain action outcomes in management's existing `call-audit` boundary, not
audio or transcripts. A run prefix avoids a second user-searchable index.

## Evidence timing

**Decision.** Automate deterministic comparison and document the live protocol
in this change. Keep SC-003/004 explicitly pending until the authorized `int`
run in #267. [Terraform delivery](../../docs/runbooks/terraform-delivery.md) runs only
from `main`; the maintained [capacity record](../../docs/capacity.md) separates
local checks from live evidence. A simulated result cannot certify network or
audible latency. The handoff must preserve the measurement obligation without
requiring a deployment from a feature branch.
