# Conversation record data model

The [1.0.0 schema](contracts/conversation-records.openapi.json) defines the
public projection. Store only runtime-generated or trusted configuration
metadata. No extra fields, raw events, identity (including hashes), permits,
model strings, tool inputs/outputs, caller content or contact data. Never
serialize the slot, history, exception or request. Correlation and trace ids
belong to the structured events, not the public document.

**Inactive increment (FR-036):** These are enabled-mode entities. With
metadata off, create no record or model item, refresh no record expiry,
and do not introduce ordering fields on original-format authority or
history documents. Existing extended documents must remain readable.
Preserve prior markers on ordinary saves and existing expiry semantics;
never backfill, reset or strip evidence as a downgrade.

## Field index

The following names resolve to the identically named component properties
in the linked schema (including inherited `Position` fields). Apply both
the schema constraints and the cross-field rules below. Internal fields
never enter the public projection.

| Entity | Fields |
| --- | --- |
| Position | `id`, `startedAt`, `channels`, `currentAgentId`, `currentCommunityId` |
| Record | `schemaVersion`, `status`, `origin`, `runId`, `itemId`, `revision`, `revisionsUsed`, `entryAgentId`, `firstCommunityId`, `lastCheckpointAt`, `lastReplyAt`, `handovers`, `toolCalls`, `interruptOffsetsMs`, `switches`, `failedTurns`, `reopenOffsetsMs`, `handoverCount`, `toolCallCount`, `interruptCount`, `switchCount`, `failedTurnCount`, `reopenCount`, `truncated`, `endedAt`, `lengthSeconds`, `endReason`, `outcome` |
| Revision | `id`, `number` |
| Handover | `fromAgentId`, `toAgentId`, `communityId`, `path`, `result`, `offsetMs` |
| ToolCall | `toolId`, `actionName`, `offsetMs`, `durationMs`, `outcome` |
| FailedTurn | `offsetMs`, `code` |
| Internal | `kind`, `ttl`, `idleSeconds`, `activeSince`, `sumPreviousActiveMs`, `running`, `dueAt` |
| Model | `id`, `lastCallAt`, `lastCallOutcome`, `ttl` |
| Page | `items`, `continuationToken`, `potentiallyIncomplete` |
| Counts | `total`, `byChannel`, `switches`, `byOutcome`, `byFirstCommunity`, `interrupts` |
| Bucket | `start`, `counts` |
| Aggregates | `bucket`, `buckets`, `totals`, `potentiallyIncomplete` |
| Live | `elapsedSeconds` |
| Error | `error` (fixed `code`) |

## Keys and time

| Document in `conversation-records` | Identity and lifetime |
| --- | --- |
| `kind=record` | `id` and partition key = accepted text `conversationId` (not the per-turn slot) or ready voice `sessionId` (not provider id). Today UUID hex and `test-` + UUID hex. `schemaVersion=1.0.0`. |
| `kind=model` | Reserved `model:text` or `model:voice`, unreachable as conversation ids. `lastCallAt`, `lastCallOutcome` (`success`/`failure`), `ttl=-1`; no replica history. |

Use UTC timestamps with fixed precision for comparison and monotonic
durations. All event offsets are nonnegative integer milliseconds from the
**original** start, including elapsed gaps; length is not an offset. Use
positive `ttl` seconds per record based on immutable origin, measured from
Cosmos `_ts` at the last successful write. Never return a document at or
after `_ts + ttl`, even before physical deletion. Read-only projections
never touch TTL. No linkage that renews history or evaluation data.

## Record invariants

- One channel and empty `switches` in v1.0; #121 may add switches in a
  minor version. Origin is `console_test` for current permits. Reserve
  `production`, `simulated_caller`, `quality_run` for trusted sources,
  never a request setting. Optional opaque `runId`/`itemId` only for
  the latter two (#126); no owner, join to content or new caller protocol.
- Keep immutable start revision (id and positive number), entry agent and
  `startedAt`. Keep distinct revision pairs in observed order, start plus
  seven most recently used others; signal overflow with `truncated`. Latest
  pinned turn supplies current position and idle seconds (30–120 today).
  First community is latched at the first applied routing handover into
  a community, not a refused target. Null until then.
- Count each applied/refused handover, completed tool call, real speech
  interruption, failed text turn, reopen and switch separately. Record
  only configuration-resolved agents, tool id and reviewed action name.
  Use `HandoverReason` and `HandoverPath` from `domain/shared_history.py`;
  classify capability success, refusal, deadline and other failure as
  `ok`, `denied`, `timeout`, `error`. Measure from invocation, not model
  step start. A failed turn carries only a mapped public code or
  `lost_client`. Offset arrays and failed turns share the event budget.
- Cap event rows across all arrays at 256. Bound the **entire** compact
  UTF-8 application document including internal state and TTL to 32,768
  bytes. Reserve maximum space for mutable header, counters, revisions,
  reconciliation and end fields before appending; test escaped Unicode.
  On first overflow latch `truncated`, stop appending detail, continue
  updating counters, current position and decision facts. Never calculate
  counts, outcome or length by replaying a possibly truncated list.

## Lifecycle and concurrency

Integrity: every record write is conditional on the stored version, repeated updates count once, a committed goodbye never changes, and a write that cannot be proved safe is counted as one loss.

Transition: stored history and admission documents without order fields stay valid and mean no tracked order; new fields are written only while recording is on, and compatible readers must run everywhere before that.

Internal state includes `running` (false between turns), `idleSeconds`, next
UTC `dueAt`, UTC `activeSince`, `sumPreviousActiveMs` (sum of previous
**active** spans, initially zero), and outcome facts below. Keep one bounded
per-turn contribution identified by a runtime-generated nonce and sequence
for each pending turn, never by an actor or provider identifier.
See [text ordering](contracts/text-order.md) for the private predecessor
and terminal fields. They are not part of the management projection.

| Input | Transition and effective time |
| --- | --- |
| New admission | `active`, first interval begins at `startedAt`. Create acts as initial liveness evidence. No end fields. |
| Text waiting → running | Immediately submit the running state. Set `lastCheckpointAt` to turn start, independent of the periodic timer. |
| Running voice or text | Refresh `lastCheckpointAt` on periodic checkpoints at ten-second intervals; at age ≥30 s project `ended/runtime_restart/error` at last liveness evidence. |
| Nonterminal text turn finishes, including failure | Immediately submit `active/waiting`; anchor `lastReplyAt` to last reply, final error or disconnect. No heartbeat while waiting. At `now >= lastReplyAt + idleSeconds`, project `ended/idle` at `lastReplyAt`, not detection time. |
| Successful text goodbye or final voice signal | End once with actual reason and time. Failed text never closes just because the controller is cleaned up. |
| Text after idle or restart | Submit resume with fresh running evidence. Reuse id and original bucket. Clear end, length, reason and outcome, start another interval and append reopen offset. Keep previous active duration. |
| Text after goodbye | Leave record and TTL untouched, count in a late-turn metric only. Do not change existing conversation behavior. |
| Continuation without a visible record | Order behind known pending creation; recheck off-path within the existing retry budget. If found, reconcile once under the rules above. Positive evidence of absence yields only the missing-record metric; uncertainty at deadline yields one unresolved drop instead. No reconstruction or shared receipts. |

Create and resume carry their own initial state; a terminal turn goes
straight to final, not through a synthetic waiting transition. Count a
necessary waiting snapshot only if not covered by an existing write.
Reads use committed state visible to the reader (R2), not queued state.
A crash before commit can leave the prior state; once visible, a committed
transition supersedes the prior deadline without a periodic checkpoint.
For a running record, schedule against the previous `lastCheckpointAt`
plus 30 s. The next evidence must reach both replicas before that instant
under healthy load. Neither enqueue nor dispatch extends `dueAt`. Waiting
text still uses `lastReplyAt` plus `idleSeconds`.

At end, `lengthSeconds = (sumPreviousActiveMs + endMs - activeSinceMs) / 1000`.
Compute from interval boundaries, not rounded intermediate lengths. For
waiting live text show elapsed so far; final idle wait is removed at close.
Use the same projection for all reads, sweep and resume. Sweep due active
ids every five seconds in bounded batches; conditional finalization loses
to a newer turn, never overwrite a reopened record. Recheck on conflict.

Serialize work per id within a replica. Worker reads stored state, applies
only uncommitted increments and rows, and creates if new or replaces with
`If-Match`. Use stable mutation ids across retries, sequence high-water
marks for running contributions and a bounded recent-id set covering the
retry window. On ambiguous success, duplicate create or 412 reread before
retry; never blindly append or re-create an expired continuation. If
deduplication cannot be proved, fail and count loss rather than double
count. Keep later turn state by admission time with nonce tie-break;
older contributions may add missing counts, never revert current state.
Fence completed generations and discard stale checkpoints. Apply the
ten-second spacing across replicas only to periodic checkpoints, never
to lifecycle writes. When a close is due before a delayed contribution
is persisted, reconcile by its event time, not dequeue time. One final
per transition. Read projections do not write on every request.

Merge `community_answer` by logical OR, preserving the latest turn's other
facts and position. Recompute an already-ended non-goodbye outcome from
the combined facts and unchanged reason. Retain the preceding interval's
close deadline as a lower bound for the current reopen. An earlier admission
at or beyond that bound can move `activeSince` and the corresponding retained
offset earlier, never creating an extra row or modifying a previous interval.
Recalculate ended length from the unchanged previous sum and corrected span,
even when offsets are truncated. A committed goodbye admits no updates.

## Outcome and model state

Store facts independently: last turn failed, public voice failure or
disconnect, outstanding work at end, last work timed out in tool, subsequent
answer, routing-to-goodbye before community answer, any community answer,
and last request answered by community. Replace last-turn facts on retry.
Evaluate FR-010 in order: error (including restart), unanswered tool
timeout, advisor (disabled), ended at routing, caller left, resolved,
then `unresolved` if none matched. Keep the actual `endReason`.
Test overlapping rules. A deadline that is also a public failure matches
error first. Do not infer satisfaction.

For each model use a two-entry local latest-value map, dirty flag and
monotonic next-write time per replica. Coalesce calls during cooldown;
flush the newest dirty pair at eligibility. Compare **pairs** by UTC
timestamp, deterministic outcome tie-break, never move backwards on a
race. On conflict retain dirty state for next eligible slot. No probes
or status reads refresh this data. With no observed call return nulls.
Converge to the latest committed pair after restart. Until replication
reaches a cold replica, its reads may return an older committed pair (R5).
A newer local observation may be lost before the trailing flush commits (R5).

## Read projections

Filter by start in `[from,to)`, combining exact filters with AND. Revision
matches retained revision ids; community and agent match visited positions
(entry/current and applied destinations), tool matches recorded calls.
Refusal alone is not a visit. Preserve community id with applied handovers
and use the latched first community as visit evidence. Effective active
records have no outcome. Live has no range or origin default restriction.

`Page.potentiallyIncomplete` and `Aggregates.potentiallyIncomplete` are
required booleans over the whole requested range, independent of the
cursor. Set true if an unexpired truncated record passes all non-lossy
predicates (time, id, origin, channel and effective outcome) but lacks
evidence for any requested revision, community, agent or tool. This is a
conservative warning, not a match. Include only proven matches. Return
false without those filters. Check excluded candidates even for an empty
page or zero totals. Unfiltered counts use the full counters and latched
facts, not row lengths. A failed query is still a 503, never a flagged 200.

Use UTC epoch-aligned five-minute, hour and day boundaries. Count records,
each channel present, switches, interrupts, first routed community if any
and ended outcomes only. Missing map keys mean zero. Return ordered buckets
and an independently accumulated whole range. For #125 compute p50, p95
and p99 by sorted rank `ceil(p × n)` (one-based), null for no samples,
over **all turns** per scope, never summaries of summaries.
