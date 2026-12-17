# Recording data model

## Ownership and lifetime

| Entity | Required values and invariants |
| --- | --- |
| Availability | `enabled` is a backend boolean, default false. #194 leaves `int` unbound and every environment off. A bound store with capture disabled is a different state: reads and cleanup continue. `record` is the Test page choice, initially false, scoped to one start attempt in one tab, never to a profile, cookie or persistent browser store. |
| Request | Optional signed speech extension (`v` = 1, `requested` = true). `source` = `test_lab` forbids `runId`; `simulated_caller` and `quality_run` require it. Owner derives from `StartPermit.actor_key` (SHA-256 of UTF-8 tenant ID, NUL, actor ID), the tester or run starter. No display name. |
| Recording | One per recorded leg. Immutable `id`, `environment`, `ownerKey`, `source`, optional `runId` as above, `conversationId`, `leg`, published `revisionId` and `revisionNumber`, UTC `startedAt`. Today `sessionId` identifies the voice conversation and its only leg (1); an agent or generation change is not another leg. No transcript, prompt, tool result or user label. |
| Track | `direction` is caller or assistant. Mono 24,000 Hz, PCM16LE before compression. `bytes` counts compressed data, `frames` retain observed offsets, `peaks` cover 20 ms each. Both begin at session zero; pad gaps and the shorter side with silence. |
| Commit | Atomic track pair, cumulative `callerBytes` and `assistantBytes`, common `samples` including gaps, seek index `windows` and `state` per [media v1](contracts/media.md). No secondary media index, untracked file or permanent mix. |
| Audit | One `id` per attempt except authorized run retries, which share one operation. UTC `timestamp`, partition `dayBucket`, `actor` key or fixed anonymous/system actor, `action`, `recordingId` **or** `runId` and `deletedCount`, `outcome`, bounded `reason` and `correlationId`. Only a run-owner audit with `outcome=pending` may carry `lastProgressMs`, initialized at reservation to UTC milliseconds since the Unix epoch. The [five-minute stall check](../../docs/runbooks/monitoring.md#recording-alerts) uses the original `timestamp` for legacy audits without this field. Never persist invalid raw identifiers. No audio, peaks, text, URLs or claims. Use management `call-audit` TTL (`int`: 86,400 s) for completed actions, not audio retention. |
| Checkpoint | On the same run-owner audit only: `phase` (`verify`, `delete`, `done`), `cursor` (opaque listing continuation during verification only), `pending` (at most one in-flight recording ID and ETag during deletion). Only a confirmed change to the checkpoint or `deletedCount` advances `Audit.lastProgressMs` in the same conditional write. A retry alone changes neither the progress time nor the retention deadline. On success, set `phase=done` and remove the private `cursor`, `pending` and `Audit.lastProgressMs` fields. |

An opaque recording ID is `t_` + 32 random lower-case hex digits, or `r_` +
32 hex run digits + `_` + 32 random hex digits. Run IDs are unique per
environment, assigned by a trusted issuer and never reused. Fixed syntax maps
to `v1/test/<random>` or `v1/run/<run>/<random>` in the configured container;
no caller-supplied paths. The ID is a locator, not authority. Verify the stored
scope, owner, source and IDs against the request before any disclosure. A run
has one starter; never infer ownership from a tester role.

For a drained run, derive `Audit.id` and a reserved `Audit.dayBucket` partition
from a namespaced hash of environment and run ID, not the retry date. Other
audits keep UTC day buckets. Bind the first verified owner immutably. Create
once and advance by conditional replacement so concurrent retries, midnight
and replica restarts cannot fork progress or double-count a removal. Keep
pending state for at most 31 days from the first request after drain (the
maximum remaining erasure window, never extended on retry); on completion
drop the checkpoint details and apply normal audit TTL. Never extend the
lifetime of media.

## State transitions

```mermaid
stateDiagram-v2
    [*] --> Unrecorded: no request or policy refuses
    [*] --> Capturing: eligible at ready
    Capturing --> Complete: normal end and final commit
    Capturing --> Incomplete: bound or failure with prefix
    Capturing --> Failed: failure without prefix
    Capturing --> Unrecorded: no exchanged frames
    Complete --> Unreadable: owner deletion or expiry
    Incomplete --> Unreadable: owner deletion or expiry
    Failed --> Unreadable: owner deletion or expiry
    Unreadable --> [*]: object removed
```

- `Capturing` is internal, never a playable finished state. Create on first
  accepted frame, with immutable metadata. A short call flushes a partial
  window. A clean close, including a completed goodbye, can be complete;
  disconnect, cancellation or unconfirmed flush cannot. Preserve sent frames
  on interruption. If a terminal append fails, treat a nonterminal object
  older than the absolute 600 s limit plus 15 s drain as incomplete with its
  committed prefix, failed if empty. If creation itself failed, the terminal
  failure event is the only available evidence; never invent playable bytes.
- Start is the `ready` UTC instant, not last access or upload. At `start +
  2,592,000 s` deny all reads, including later ranges. Individual deletion
  during capture or finalization is an audited missing-equivalent `404` and
  changes nothing. Once stopped and finalized, complete, incomplete and
  failed objects are deletable in full. No retry may recreate them. Run
  deletion requires quiescence and verified erasure as defined in
  [management v1](contracts/management.md#deletion-and-audit).
- Audio, timing, peaks and identifying metadata are personal data with the
  same regional boundary and deletion. Only action evidence follows audit
  retention. A future #158 copy requires current playback **and** dataset
  permissions and disclosure of changed access and retention. It never
  changes the original expiry. No copy operation, conversation deletion,
  searchable library or playback screen here.
