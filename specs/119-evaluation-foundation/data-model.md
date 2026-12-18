# Evaluation records and invariants

All keys are service-issued opaque IDs scoped to one environment and organization.
Times are UTC. An asset has a high-water version counter, latest surviving pointer,
policy and ETag. Numbers are never reused. Immutable means no in-place update of
published input, not permanent permission to read it.

```mermaid
erDiagram
    CALLER ||--|{ CALLER_VERSION : publishes
    CALLER_VERSION }o--o{ JUDGE_VERSION : pins
    JUDGE ||--|{ JUDGE_VERSION : publishes
    JUDGE_VERSION ||--o{ RATING : qualifies
    DATASET ||--|{ DATASET_VERSION : publishes
    DATASET_VERSION ||--o{ MEMBERSHIP : orders
    MEMBERSHIP }o--|| CASE : references
    CASE ||--o| AUDIO : uses
    CASE ||--o| EXPIRY_METADATA : retains
    MEMBERSHIP o|--o{ RATING : receives
    OWNER ||--o{ DRAFT : edits
```

## Shapes

The field names below define the shapes used by [the API](contracts/evaluation.md).
Validate strict types, required fields and references on the server. Reject
unknown fields, malformed UTF-8 and controls except LF/tab in free text;
reject controls, separators and relative path segments in names. Count bytes
before normalization, preserve text verbatim, never treat it as instructions
or paths. Reject an invalid whole save, not just the offending case.

| Record | Stored fields and constraints |
| --- | --- |
| Caller version | Name, summary, `voice`, `text` or `voice_then_text` plan, instructions ≤4,096 UTF-8 bytes, persona (language, accent, background, mood, interruptions), positive minute/turn limits, ≤10 criteria of ≤200 characters, judge ID/version pairs. Synthetic; manual `ready`, trusted #160 origin forces `needs_review` until a subsequent editor save. |
| Judge version | Name, type (`llm`, `code_check`, `audio_check`, `audio_judge`, `human_rating`), scale (`pass_fail`, `one_to_five`), rubric ≤8,192 bytes, pinned deployment/model version for model-based types, inputs (transcript, trace, case), dataset/caller scope, channels, gate flag, inclusive 80–100 percentage threshold and unsure-to-human flag. References only; never execute. |
| Dataset version | Name, source (`synthetic_speech`, `simulated_callers`, `chats`, `human_ratings`), classification (`none`, `synthetic`), use (`quality_gate`, `exploratory`, `judge_calibration`), ordered manifest of 0–2,000 distinct case IDs and immutable content references. `recorded_calls` and `real` are restricted markers, never admitted. No independently addressable case history. |
| Case | ID, scenario tag, voice/text channel, expected agent or community ID, duration if audio, original storage time, optional deadline. Erasable object holds name, expected result and either text turns or complete transcript (independent limits below); audio is a separate object. At least one turn, each with `caller` or `agent` and nonblank text. No tool fields. |
| Expiry metadata | Internal case projection only: ID, approved scenario code, channel, optional duration, validated target ID and expiry time. No names, labels, generated fields, results, text, media or object links. |
| Draft | Owner reference, asset kind and reserved ID, base version/ETag (absent for new), own ETag, partial changes and private staging references. One per existing asset/owner, ≤20 new assets per owner. Not a version. |
| Rating | Immutable ID, server rater and time, judge ID/version and criterion, exactly `pass`/`fail` or integer 1–5 matching the scale, dataset ID/version/case ID or run/item IDs, optional superseded ID. Same rater, target and criterion for corrections; preserve both. |
| Tombstone | ID, version, deletion time, original dataset counts if applicable. No content. Retain a separate access-policy marker for protected references including ratings. |

Canonical field names for the constraints above (in descriptive order):

- `Asset.id`, `Asset.version`, `Asset.latest`, `Asset.policy`, `Asset.etag`
- `Caller.name`, `Caller.summary`, `Caller.channelPlan`, `Caller.instructions`,
  `Caller.persona`, `Caller.minutes`, `Caller.turns`, `Caller.criteria`,
  `Caller.judges`, `Caller.reviewState`
- `Judge.name`, `Judge.type`, `Judge.scale`, `Judge.rubric`, `Judge.model`,
  `Judge.inputs`, `Judge.scope`, `Judge.channels`, `Judge.gating`,
  `Judge.gateThreshold`, `Judge.unsureToHuman`
- `Dataset.name`, `Dataset.source`, `Dataset.classification`, `Dataset.use`, `Dataset.cases`
- `Case.id`, `Case.origin`, `Case.scenarioTag`, `Case.channel`, `Case.expectedTarget`,
  `Case.duration`, `Case.firstStoredAt`, `Case.expiresAt`, `Case.name`,
  `Case.expectedResult`, `Case.turns`, `Case.transcript`, `Case.audioRef`
- `Draft.owner`, `Draft.kind`, `Draft.assetId`, `Draft.baseVersion`, `Draft.baseEtag`,
  `Draft.etag`, `Draft.changes`, `Draft.staging`
- `Rating.id`, `Rating.rater`, `Rating.time`, `Rating.judgeId`, `Rating.judgeVersion`,
  `Rating.criterion`, `Rating.target`, `Rating.verdict`, `Rating.score`, `Rating.supersedes`
- `Tombstone.id`, `Tombstone.version`, `Tombstone.deletedAt`, `Tombstone.counts`

## Case admission

- `Case.name` ≤256 UTF-8 bytes and `Case.expectedResult` ≤4,096 UTF-8
  bytes. Neither draws from the 64 KiB UTF-8 allowance for `Case.turns`
  or `Case.transcript`. Check each supplied value on draft writes and all
  values at publication. Reject overflow atomically; never truncate.
- `Case.id` is allocated in the owner's draft before staging audio. Bind
  allocation and its replay result to the draft, owner, ETag and idempotency
  key. A reserved ID is neither a shared case nor a new dataset version.
- `Case.origin` is exactly one of the [three input variants](contracts/evaluation.md#case-inputs).
  Derive `Case.firstStoredAt` and the minimum classification from verified
  inputs, never an editor-supplied timestamp. `Dataset.source=recorded_calls`
  always implies real and is refused, even when empty or staged. Refuse
  real, ambiguous and conflicting origins before staging. Do not retain raw
  attestations or source content in permanent metadata.
- `Case.scenarioTag` must match the reviewed scenario-code allowlist.
  `Case.expectedTarget` must resolve by kind and ID against the approved
  agent/community catalogue for this environment. Use a versioned, reviewed
  reference set, not client labels or direct reads of management storage.
  Reject unknowns on draft writes and saves. Recheck
  on publication; later catalogue changes never rewrite pinned references.

## Visibility and recovery

- `evaluation-control` (`/organizationId`): small heads, counters, draft
  pointers, version locators, short-lived operation state and audit intents.
  `evaluation-records` (`/bucket`): immutable version bodies, ordered
  membership and rating chains. Under [proposed Option A](plan.md#option-a-independent-cleanup-without-content-authority),
  `evaluation-cleanup` (`/bucket`) isolates mutable locator chunks, deletion
  work and expiry receipts by publication. `evaluation-audit` (`/dayBucket`):
  append-only metadata. Empty configured storage creates only control,
  records and audit; no cleanup container, grants or lifecycle rule.
  Unconfigured environments retain the original five. Monitor partition
  headroom; fail new writes before saturation, reserve space for cleanup and
  audit. Keep bulk content out of the control partition.
- Allocate a unique publication ID. Validate owner, base, references, limits,
  classification and expiry. Stage immutable records and cleanup chunks separately and
  promote new audio once to `datasetId/version/caseId/publicationId` using
  create-only writes. Verify destinations before committing. Unchanged cases
  share references to the original version's objects. A copied case in
  another dataset owns independent objects and inherits the first-storage time.
- In one control-partition batch, recheck conditional head and draft ETags,
  apply quota counters, insert version locator, advance head, consume draft
  and persist operation result and audit intents. A version locator is the
  visibility boundary. No batch of 2,000 individual writes. If the batch
  loses a race, return `409`, preserve the draft and reclaim only losing
  staging objects. Resolve an ambiguous timeout by operation ID before retry
  or cleanup. Readers require committed references and retry missing staged
  documents with bounded backoff; never return a partial version.
- Serialize policy changes, publication and reclamation with a conditional
  per-asset fence. With session consistency, validate current policy/epoch
  against the write authority (conditional operation), not a stale cached
  head. Recheck before releasing eligible data. On asset removal block new
  drafts immediately and sweep all existing drafts. Discard removes private
  objects. An outdated draft stays private after `409`.
- Deleting a version makes it inaccessible, selects the newest remaining
  version as default and leaves a tombstone. Under the fence walk retained
  manifests before reclaiming any object; never delete by version prefix.
  Drafts referencing removed shared inputs must revalidate, not resurrect
  them. Restart interrupted cleanup from a durable marker. Whole-asset
  deletion tombstones every version, including callers and judges. Previously
  stored references resolve as deleted; never repoint them to latest.
- For each FR-019 action, persist actor reference, action, entity kind, ID,
  version, outcome and correlation ID. Use a service operation ID plus action
  and subject as a unique event key. Project
  committed intents by create-only insert into the original day's bucket,
  then acknowledge; replay cannot duplicate. Persist denials and read
  decisions before replying or sending bytes. Fail closed on audit failure;
  expiry continues from its durable deletion intent. No body, rejected
  value, names, paths, prompt or provider diagnostics.

## Retention

The following rules apply to synthetic test inventory and remain mandatory
for any prior duties. Empty storage has no data grants, automated deletion
or ingestion. Before admitting data, require the separately reviewed
cleanup layout, lifecycle coverage, purge and monitoring. Storage-only
is not a rollback state for an installation with inventory.

- Join cleanup chunks by organization, publication and original case ID;
  never allow a replacement to add or reorder members. Verify the committed
  locator, policy, original deadline and ETag before replacing references
  with the FR-017 projection. A stale, missing or mismatched chunk is a
  failed sweep, not an empty version. Preserve non-pinnability before retry.
- Keep the authoritative publication intent in the same transaction as
  the control pointer. Reconcile cleanup work from committed intents under
  a stable operation ID. Commit the expiry receipt and its audit intent
  together within the cleanup partition; project to audit by create-only
  insert using the same ID. A crash between erasure and projection is
  recoverable. No replacement of prior audit entries or control heads by purge.
- Inventory all layouts, copies, abandoned staging and orphaned results.
  Verify physical absence and no stale locator before acknowledging work.
  A failed whole-asset sweep remains pending, signals failure and suppresses
  the healthy heartbeat. Retain the old responsible worker for any existing
  inventory until an independently reviewed transition proves continuity.

1. Stamp fresh content at upload or first draft write, not ID reservation.
   For internal sources verify the pinned sample or source-owner attestation
   binding content, original timestamp and classification. Refuse unverifiable
   provenance. Own the copy, never read another store.
   Carry the oldest applicable timestamp on reuse, edits and copies. No
   expiry for none/synthetic; explicit deletion still applies.
2. Any restricted marker on the source, head, version, draft or member
   blocks admission and use, including ratings, audio and historical reads.
   Never lower classification, accept a promotion to real or copy restricted
   input. Resolve ownership and deletion authority from metadata. Inventory
   restricted originals, including staging and copies, without reading
   payloads. Use original deadlines, never the time of discovery.
3. `Case.expiresAt` = first storage + 89 days for real data. At that UTC
   instant start deletion against a durable inventory of due objects. A
   separate scheduled purge checks every five minutes even if the service
   loop stalls. Reconcile missing objects idempotently, verify absence of
   every original by first storage + 90 days and escalate any failure
   immediately. Retry until verified; no lease extends the deadline.
   Tag restricted originals including staging for a Blob creation-age
   deletion backstop at 89 days. Never apply it to ordinary eligible inputs.
   The backstop cannot enforce an earlier source deadline. See [limitations](research.md).
4. Compute expiry by clock even during a stalled sweep. Retain only the
   structured projection above for referenced cases. Purge originals, copies,
   staged data and any legacy derived text. Keep only minimal deletion and
   audit evidence outside the projection. Every affected version is
   non-pinnable, even before expiry. Never substitute inputs or expose
   restricted history; metadata exists for cleanup, not a read exception.
