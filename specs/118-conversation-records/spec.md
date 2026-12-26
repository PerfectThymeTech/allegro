# Feature Specification: Console v2 · Conversation records (runtime)

**Feature Branch**: `copilot/feature-console-v2-conversation-records`

**Created**: 2026-12-12

**Issue**: #118

**Status**: Draft

**Input**: User description: "Issue #118: [Feature]: Console v2 · Conversation records (runtime)"

## Context

Today the runtime keeps nothing about a conversation once it ends, apart from
the 30-day text history of text conversations. Voice sessions leave nothing
behind. Runtime telemetry is content-free but held in memory per replica
(512 events), lost on shutdown and not readable by management. Even the "last
call" of each model reported by the status endpoint lives in the memory of a
single replica and resets on every restart. Nobody can answer "how many
conversations ran today", "where did calls go after routing" or "what happened
in conversation `c1`".

When enabled, this feature gives every conversation one content-free **conversation
record**, written and kept by the runtime for a defined retention, and readable
by management through a versioned, workload-authenticated read interface with
filters, live conversations and server-side aggregates. It also makes each
model's last call durable. There is no user interface in this feature; the
Console v2 screens (#133, #135, #143, #147, #148, #149, #161, #173, #174)
consume it later, and #125 adds per-turn timing to the record.

## Scope record

```sdd-scope
{"repair": false,
 "expected": "With recording enabled, management can list, open and count content-free conversation records and status shows the last model call. With recording off, the default, callers and stored data behave as before.",
 "source": null,
 "impact": {
   "internalOnly": {"value": "no", "fact": "Management gets new authenticated read endpoints, and status gains last-call fields."},
   "intentChanged": {"value": "yes", "fact": "This is new behavior. Later decisions added the off-by-default increment, the 3 ms turn budget and eventual last-call freshness."},
   "interaction": {"value": "no", "fact": "The feature adds no screens, and caller messages, events and errors stay the same."},
   "interface": {"value": "yes", "fact": "It adds the management read contract, the last-call status fields and the internal text order contract."},
   "data": {"value": "yes", "fact": "It adds a record container with its own expiry, two model summaries, and order fields in history and admission documents."},
   "access": {"value": "yes", "fact": "When enabled, the runtime identity gets access to the new container, and only the management workload may read records."},
   "security": {"value": "yes", "fact": "New workload-authenticated reads accept filters and page tokens that must be validated."},
   "privacy": {"value": "yes", "fact": "It stores operational metadata about conversations, without words, caller identity or secrets."},
   "breaking": {"value": "yes", "fact": "Once recording is enabled, older runtime revisions cannot read the extended history and admission documents. Public contracts stay compatible."},
   "destructive": {"value": "no", "fact": "Existing history, admission and audio data keep their content and expiry, and unsafe infrastructure transitions stop."},
   "irreversible": {"value": "no", "fact": "Recording can be switched off again on a compatible runtime while keeping stored data, grants and resources."}}}
```

## Clarifications

### Session 2026-12-14

- Q: How long should conversation records be kept before the store deletes them? → A: 90 days for `production`, 30 days for `console_test`, `simulated_caller` and `quality_run`, each configurable per environment.
- Q: When management lists or aggregates records without an origin filter, which origins should the runtime return? → A: All origins; each consuming screen chooses and shows its own default filter.
- Q: Should records of test conversations carry a hashed owner key so a future screen can show "my tests", or no identity at all? → A: No identity at all; no "my tests" filter.
- Q: Do you accept the proposed outcome rules, bucket range limits, and the capacity, latency, availability, recovery and cost targets as written? → A: Accept all as written.
- Q: Which Mermaid diagrams should the documentation use to show how records are written and read? → A: Two sequence diagrams (write path, read path) plus a state diagram of the record lifecycle, in `docs/architecture.md` and `docs/conversation-endpoints.md`, each with a Mermaid `accTitle` and `accDescr`.
- Q: How should the record of a text conversation behave while it waits for the caller's next turn, when no runtime replica is checkpointing it? → A: It stays `active` and live until the revision's idle timeout passes after the last reply; the 30-second restart rule applies only while a text turn or a voice session is running.
- Q: What should happen to the record when a text turn arrives after its conversation was closed as idle, since the stored history lets the caller continue? → A: Reopen the same record: back to `active`, end fields cleared, original start time and bucket kept, the new turns appended, and the outcome recalculated at the next close.
- Q: What end time, and so what length, should a text conversation closed as idle get? → A: The end of the last reply; the final idle wait is not counted, even though the close is detected later.
- Q: Which time should place a record in a list range and in an aggregate bucket, and should conversations that are still active count? → A: Start time; active records appear in lists and count in totals and by channel; outcomes count only ended records.
- Q: Should a text turn that fails with a public error code, or whose client disconnects, end the conversation's record? → A: No; the record stays `active` and keeps the failed turn's public error code (or lost client); a turn failure makes the outcome `error` only if the last turn failed.
- Q: Should a text turn that arrives after a goodbye, or after a runtime restart ended the record, also reopen the same record, as round 2 decided for an idle close? → A: Reopen after an idle close or a runtime restart; after a goodbye the record stays closed and unchanged, and later turns count only in metrics.
- Q: Should the length of a text record that was reopened include the time it was closed between its end and the late turn? → A: No; the length is the sum of the active periods, excluding the time it was closed and the final idle wait.
- Q: Should a record's retention (90 days for production, 30 days for test origins) run from its start time or from its last write, given that a text record can reopen? → A: From the last write (latest checkpoint or end); a reopen extends the 90-day production or 30-day test window. This does not extend the retention of identifiable evaluation data.

**Analysis pass 1** ([maintainer decisions](https://github.com/PerfectThymeTech/allegro/pull/182#issuecomment-7710608277), not implementation approval):

- Q: What if no outcome rule matches? → A: Append `unresolved` and keep the real end reason.
- Q: Which last call survives restart? → A: The latest committed pair. Show the newest known local or committed pair, flush at the next eligible minute and allow loss of unflushed updates.
- Q: How are short text turns made visible? → A: Submit immediate asynchronous running/waiting transitions in addition to periodic checkpoints. Test visibility after commit.
- Q: How are reopens budgeted? → A: One create, one resume per reopen, one final per active interval, periodic checkpoints, necessary waiting snapshots and transitions. Report retries separately.
- Q: Where does the 20/s limit apply? → A: All record writes across two replicas in rolling seconds at 100 concurrent sessions and two replacements/s. Test 100 simultaneous starts and ends separately, with zero healthy drops and drain within 20 s.
- Q: How much latency may recording add? → A: Five matched runs per mode; median paired p95 increase ≤1 ms/turn and ≤0.1 ms/frame. Report dispersion and fail if not measurable.
- Q: What do filters match after truncation? → A: Only retained metadata. Flag possible omissions on affected lists and aggregates; keep unfiltered totals exact.
- Q: What if a continuation has no record? → A: Distinguish pending creation. On confirmed absence keep chatting, count only a missing-record metric and never backfill from history.

**Analysis pass 2** ([maintainer decisions](https://github.com/PerfectThymeTech/allegro/pull/182#issuecomment-7711029598), not implementation approval):

- Q: Which traffic must fit the shared 20 writes/s? → A: Balance 50 voice and 50 text sessions lasting 50 s across two replicas, replacing one of each per second. Qualify four waiting/running cycles and a final goodbye per text session with zero drops, including immediate transitions and retries in the cap. Seven cycles test overload only; bursts stay separate.
- Q: What if a continuation's record is not visible? → A: Order behind known creates and recheck off-path within existing bounds. Apply if found; require positive evidence for absence. Otherwise count an unresolved drop at deadline and fail healthy qualification. No backfill or shared receipts.
- Q: How do we avoid false restarts under pressure? → A: Prioritize liveness by expiry. Require visibility before the previous 30 s deadline including dispatch, commit and propagation. Test read/sweep races and fail healthy qualification on a miss. Keep the rate cap and 20 s drain.

### Session 2026-12-15

- Q: How should replicas recognize a successful goodbye and order earlier contributions? → A: Allow a content-free goodbye marker and predecessor ordering in the existing history save, with stale-read handling. Keep history content and retention unchanged.
- Q: How should the seven-cycle test exercise voice calls? → A: Run the real voice WebSocket handler with a synthetic provider and a test-only admission stand-in, comparing recording enabled and disabled.
- Q: What if the loaded history could be stale before the running transition? → A: Verify freshness against the authoritative history version off the chat path within existing bounds. Do not write history for verification. On unresolved evidence count a drop rather than risk an unsafe record write.
- Q: How can a goodbye account for a failed or disconnected turn that never saved history? → A: Include bounded, content-free predecessor ordering in existing conditional admission operations, with an opaque conversation key only for the pending-work window. No record receipt, extra write or public field.

### Session 2026-12-20

- Q: Which evidence may move from merge to activation? → A: [@marvinbuss approved only the timing delta](https://github.com/PerfectThymeTech/allegro/pull/182#issuecomment-7890677662) for the [inactive increment](https://github.com/PerfectThymeTech/allegro/pull/182#issuecomment-7887764621). Retain every current required check and T065 until [#287](https://github.com/PerfectThymeTech/allegro/issues/287) actually enforces the replacement. No threshold, correctness, review or safety waiver.

### Session 2026-12-21

- Q: Linux turn medians ranged from 1.28 to 2.56 ms across hosted and local runs, and profiling attributes much of the remainder to encoding stored authority data in its existing format. What turn latency may recording add? → A: @marvinbuss decided on 2026-12-21 in the live session: a median paired p95 increase of at most 3 ms/turn, superseding the 1 ms/turn answer of analysis pass 1. Keep 0.1 ms/frame and every existing load, parity, reliability and data-loss test. Require production-representative qualification before first activation. No storage-format change, and no other threshold, correctness, review or safety change ([R9](research.md#r9-turn-latency-budget-of-3-ms)).

### Session 2026-12-22

- Q: Under the account's Session consistency, a replica that restarts can first read an older committed last-call pair until replication reaches it. Must its first status read already show the latest committed pair? → A: @marvinbuss chose eventual freshness on 2026-12-22. A cold replica may briefly show an older committed pair, and no particular read is guaranteed fresh. Status converges to the latest committed pair without a restart or manual step. Keep the newest locally known pair, and keep conditional writes that cannot overwrite a newer committed pair. No permission, consistency, TTL, latency, activation or schema change ([R5](research.md#r5-durable-last-call-is-not-a-reachability-probe)).

## User Scenarios & Testing *(mandatory)*

Acceptance scenarios: the numbered cases under the seven user stories below cover recording, reads, aggregates, live status, last calls and store failures; FR-036 and SC-011 cover recording switched off.

The seven stories describe enabled behavior, tested offline. This increment
must remain inactive at merge. An operator upgrading with no setting, an
off setting or an invalid setting must not inadvertently start recording.
Existing calls, status, history and the independent test voice recording
feature must continue to work. When disabling a previously enabled runtime,
preserve retained data and its original expiry; do not remove resources or
access to make a comparison pass. If safe preservation is uncertain, stop.

### User Story 1 - Every conversation leaves a content-free record (Priority: P1)

When a text conversation starts or a voice session becomes ready, the runtime
creates a record for it, keeps it current while the conversation runs, and
finalizes it when the conversation ends, with the agent path, handovers, tool
calls, interrupts, end reason and exactly one outcome. The record never holds
content or caller identity.

**Why this priority**: Every other story, and every consuming screen, needs
records to exist first.

**Independent Test**: Run one text conversation and one voice session against
the runtime with a test store, end them in each supported way, and read the
stored records directly: each has the expected fields, status, end reason and
outcome, and a privacy scan finds no forbidden content.

**Acceptance Scenarios**:

1. **Given** a text conversation starts (open request or first turn), **When**
   the runtime admits it, **Then** a record is created with `status: active`,
   its id (the conversation id), start time, channel `text`, revision id and
   number, origin and entry agent.
2. **Given** a voice session reaches `ready`, **When** it is admitted, **Then**
   a record is created with the session id, channel `voice` and the same
   fields.
3. **Given** an active conversation, **When** time passes, **Then** its record
   gets at most one periodic checkpoint per 10 seconds and one final write
   per active interval. Text state transitions do not wait for a checkpoint.
4. **Given** a conversation ends (voice ended or failed, text goodbye, text
   idle close, runtime restart), **When** the end is final, **Then** the
   record has `status: ended`, an end time, its length in seconds, an end
   reason and exactly one outcome (see FR-010).
5. **Given** a handover is applied or refused, **When** the record is next
   written, **Then** it lists the from and to agents, the path (`peer`,
   `direct`, `routing`, `lifecycle`), the result (`applied` or the refusal
   reason) and the offset from the start.
6. **Given** a tool call ends, **When** it is recorded, **Then** the record
   lists tool id, action name, start offset, duration in milliseconds and
   outcome (`ok`, `error`, `timeout`, `denied`), never arguments or results.
7. **Given** the caller speaks over the voice assistant, **When** the runtime
   interrupts speech, **Then** the interrupt count and the event's offset are
   recorded.
8. **Given** a record would exceed 256 events or 32 KiB, **When** more events
   arrive, **Then** counts stay correct, further event rows are dropped and the
   record is marked truncated.
9. **Given** any record, **When** the privacy scan inspects it, **Then** it
   contains no transcript, audio, prompt, tool argument or result, model
   output, permit, actor or tenant id, IP address, phone number or token.
10. **Given** a text conversation waiting for its caller's next turn, **When**
    the revision's idle timeout passes after the last reply, **Then** the
    record ends with end reason `idle` and an end time equal to the end of the
    last reply, so the final idle wait is not part of its length.
11. **Given** a text conversation closed as idle or ended by a runtime
    restart, **When** a new turn with its conversation id arrives, **Then**
    the same record returns to `active` with its start time kept and its end
    fields cleared, the new rows are appended, and it gets a new end time, end
    reason and outcome at its next end.
12. **Given** a reopened text record, **When** it ends again, **Then** its
    length is the sum of its active periods (from the start, or from each
    reopen, to the following end time), so neither the time it was closed nor
    the final idle wait counts.
13. **Given** a text turn fails with a public error code or loses its client,
    **When** the turn ends, **Then** the record stays `active` and lists the
    failed turn's offset and public error code (or lost client); at the
    record's next end, the outcome is `error` only if its last turn failed.
14. **Given** a retained text record ended by goodbye, **When** a later turn with
    its conversation id arrives, **Then** the record stays ended and
    unchanged, and the late turn counts only in a content-free metric.
15. **Given** a server time limit before any community answer and no earlier
    rule matching, **When** finalized, **Then** the reason is `time_limit`
    and the outcome is `unresolved`.
16. **Given** a valid continuation with no retained record, **When** absence
    is confirmed, **Then** the chat continues with only the missing-record
    metric. A pending creation is not missing.
17. **Given** a continuation races a create, **When** a bounded recheck
    finds the record, **Then** the turn is reconciled once. If absence is
    still uncertain at deadline, count one unresolved drop, not a missing
    record, and leave the chat unaffected.

---

### User Story 2 - Management reads one record and lists records (Priority: P1)

An operator, through management, opens one conversation by id and sees its
path, handovers, tool calls, interrupts and outcome; an editor lists
conversations for a time range and filters them by origin, channel, outcome,
community, revision, agent and tool, so tests never mix with production.

**Why this priority**: The Conversations list (#133) and detail (#143) need
this, and it is the primary way to answer "what happened in conversation
`c1`".

**Independent Test**: Seed records, then call the list and single-record reads
with a valid management workload token and with invalid callers; check
filtering, ordering, paging, 404 and 401/403 answers against the published
contract.

**Acceptance Scenarios**:

1. **Given** management lists records for a range of at most 31 days with
   optional filters (origin, channel, outcome, community, revision, agent id,
   tool id, record id), **When** the workload token is valid, **Then** it gets
   the records whose start time falls in the range, active ones included, at
   most 100 per page, newest first, with a continuation token.
2. **Given** an unknown or expired id, **When** management reads it, **Then**
   it gets `404` with a fixed error code.
3. **Given** any caller without the management workload role, **When** it
   calls any record read, **Then** it gets `401` or `403` with a fixed error
   code and no record data.
4. **Given** a record whose retention, counted from its last write, has
   expired, **When** management lists or reads it, **Then** no read returns
   it.
5. **Given** the record store is unavailable or does not answer in time,
   **When** management calls any record read, **Then** it gets `503` with a
   fixed error code within 5 seconds and no partial data.
6. **Given** a filter whose only match was discarded, **When** listing,
   **Then** the record is absent and the response flags possible omissions
   even on an empty page.

---

### User Story 3 - Management reads aggregates (Priority: P1)

An operator sees conversation counts by channel and outcome for the last hour,
day or week, and where calls went after routing, computed by the runtime.

**Why this priority**: The Overview KPIs, traffic and routing views (#148,
#161) and Needs attention (#173) need server-side aggregates; computing them
in a browser from pages of records does not scale.

**Independent Test**: Seed records across several buckets and call the
aggregates read for each bucket size; compare the counts with a direct
computation over the seeded records.

**Acceptance Scenarios**:

1. **Given** management asks for aggregates with a range and a bucket of `5m`
   (range up to 24 hours), `hour` (up to 31 days) or `day` (up to 366 days),
   **When** the runtime answers, **Then** each bucket holds counts by channel,
   channel switches, counts by outcome, counts by first community after
   Routing and interrupts, plus the same totals for the whole range.
2. **Given** a range longer than its bucket allows, **When** management asks,
   **Then** it gets `400` with a fixed error code.
3. **Given** an aggregates request that includes percentiles of a per-turn
   value (#125's timing, once present), **When** the runtime answers, **Then**
   p50, p95 and p99 are computed over all turns of each bucket and of the whole
   range; a range value is never an average of bucket values.
4. **Given** active and ended records in a range, **When** management asks for
   aggregates, **Then** each record counts in the bucket of its start time, in
   the totals and by channel, and only ended records count by outcome, so
   outcome counts can add up to less than the total.
5. **Given** truncation could hide a filter match, **When** aggregating,
   **Then** only retained matches count and the response flags the gap.
   Without filters the full counts remain exact.

---

### User Story 4 - Management sees live conversations (Priority: P2)

An operator sees the conversations in progress, with channel, current agent,
current community and elapsed time.

**Why this priority**: The Overview "Live now" panel (#147) needs it; it is
useful but not required to answer historical questions.

**Independent Test**: Start voice and text conversations, let a voice session
stop checkpointing and let a text conversation wait between turns, then call
the live read: the stopped voice session drops out once 30 seconds pass
without a checkpoint, the waiting text conversation stays until its idle
timeout passes after its last reply, and each returned conversation has the
expected fields.

**Acceptance Scenarios**:

1. **Given** management calls the live read, **When** it answers, **Then** it
   returns every live record (FR-022), with channel, current agent, current
   community and start time.
2. **Given** a voice session or a running text turn whose replica stopped
   without finalizing it, **When** more than 30 seconds pass without a
   checkpoint, **Then** it no longer appears as live.
3. **Given** a text conversation waiting for its caller's next turn, **When**
   no checkpoint is written, **Then** it stays live until the revision's idle
   timeout passes after its last reply.
4. **Given** a two-second turn, **When** its running and waiting writes
   commit and become visible, **Then** reads use the running restart rule
   and then the waiting idle deadline without waiting for a periodic write.
5. **Given** a running session under qualified healthy load, **When** reads
   and a sweep race an update, **Then** both see fresh evidence before the
   previous restart deadline and neither reports a false restart.

---

### User Story 5 - A model's committed last call survives restarts (Priority: P2)

An operator sees "Idle 3 days" for a model, and it stays true after a restart
or on another replica.

**Why this priority**: Service health (#135) and Needs attention (#173) show
it; today it resets on every restart.

**Independent Test**: Restart before and after the trailing flush. Compare
the status pair on two replicas with the latest committed call (SC-006).

**Acceptance Scenarios**:

1. **Given** a real call to the text model or the voice model ends, **When**
   the runtime records it, **Then** it updates local status and persists the
   newest pair at the first eligible opportunity, even without another call.
2. **Given** several replicas or a restart, **When** management calls the
   status endpoint, **Then** it returns the newest known local or committed
   pair in its existing fields. A restart can lose an unflushed update, and a
   cold replica may briefly show an older committed pair before it converges.

---

### User Story 6 - Conversations are unaffected by the record store (Priority: P1)

When the record store is slow or down, conversations keep working at full
speed; records are retried within a bounded buffer or dropped, and operators
are told.

**Why this priority**: Recording is observability; it must never degrade a
call (Principles V and VI).

**Independent Test**: Run conversations against a store that is slow, then
failing, then recovering; measure turn and frame latency against a baseline,
check the failure event, dropped-records metric, drop order and the time until
writes resume, and compare the caller-facing events with recording disabled.

**Acceptance Scenarios**:

1. **Given** the record store fails or is slow, **When** a conversation is
   running, **Then** the conversation is unaffected, writes are retried within
   a bounded buffer or dropped (checkpoints before final records), and a
   failure event and a dropped-records metric are emitted.
2. **Given** drops continue for a sustained period, **When** the alert rule
   evaluates, **Then** an alert fires above its documented threshold, names
   its owner and points to a runbook entry.
3. **Given** the record store recovers after an outage, **When** the next
   checkpoint or final write is due, **Then** writes resume within 30 seconds
   without a restart or manual step.
4. **Given** recording is enabled, disabled or failing, **When** the same
   conversation runs, **Then** the caller receives the same events and
   answers: recording changes no prompt, instruction, tool, routing or
   handover rule.

---

### User Story 7 - Origin separates tests from production (Priority: P2)

Every record carries the origin of its conversation, so console tests,
simulated callers and quality runs never mix with production figures.

**Why this priority**: Today every conversation is a console test; the
distinction must exist before evaluation runs (#126) and a production client
arrive.

**Independent Test**: Admit conversations with each origin and read their
records and aggregates filtered by origin.

**Acceptance Scenarios**:

1. **Given** a conversation's admission, **When** its origin is set, **Then**
   it is one of `console_test` (the Test Lab, today's Test page),
   `simulated_caller` and `quality_run` (both set by #126), or `production`
   (a later production client).
2. **Given** a conversation admitted today through the Test page, **When** its
   record is created, **Then** its origin is `console_test`.

---

### Edge Cases

- A text conversation has no explicit end event: it ends on goodbye, or when
  no new turn arrives within the revision's idle timeout after the last reply
  (end reason `idle`). Between turns its record stays `active` and live
  without checkpoints. An idle close sets the end time to the end of the last
  reply, so the final idle wait is not part of its length, even though the
  close is detected later.
- A text turn arrives after an idle close or after a runtime restart ended
  the record (the stored history lets the caller continue for 30 days): the
  same record reopens. It returns to `active`, its end time, length, end
  reason and outcome are cleared, and it keeps its start time, so its list
  position and bucket do not change. The new rows are appended, and it gets a
  new end time, end reason and outcome at its next end; until then it counts
  in no outcome. Its length is the sum of its active periods, so the time it
  was closed is not counted.
- A text turn arrives after a successful goodbye while the record is
  retained, even before its final write is visible or with stale history:
  the later turn cannot change the record. Reconcile pending pre-goodbye
  contributions before the one terminal commit. No later write may change
  its version, end time or expiry.
  The late turn, and its handovers and tool calls, are not recorded; it
  counts only in a content-free late-turn metric, and the conversation does
  not appear in the live read.
- A text turn fails with a public error code or loses its client: the record
  stays `active`, because the stored history is unchanged and the caller can
  retry. It lists the failed turn's offset and public error code (or lost
  client). When the record ends, its outcome is `error` only if its last turn
  failed; a failed turn followed by an answered one does not make it `error`.
- A text record keeps being written while its conversation can continue:
  retention runs from its last write, so a reopen extends it. A record ended
  by goodbye is never written again and expires on schedule.
- History outlives the record: confirmed absence on a valid continuation
  counts only as missing, not as a post-goodbye turn. Never infer an end
  reason from conversation content or restore the record from history.
- A text conversation can span revisions because each turn pins the current
  revision: the record keeps the start revision plus the list of revisions
  used (at most 8).
- A replica stops or restarts while a voice session or a text turn is
  running: once its last committed liveness evidence (FR-022) is 30 seconds
  old it is no longer live, and a later sweep or read
  treats it as ended with outcome `error` (runtime restart). This rule does
  not apply to a text conversation waiting for its next turn. A later text
  turn reopens a record ended this way.
- A channel switch (#121) does not exist yet: `channels` lists one channel and
  `switches` stays empty until #121 adds switching.
- The `advisor` outcome exists in the taxonomy, but nothing produces it until
  #171 (human advisor transfer).
- A conversation produces more than 256 events or 32 KiB: counts stay correct
  and the record is marked truncated.
- The record store is down at the end of a conversation: the final record is
  kept in the bounded buffer in preference to checkpoints; if it is lost, a
  dropped-records metric shows it.
- A list or aggregates request has an invalid range, bucket, filter or
  continuation token: `400` with a fixed error code, no partial data.
- The record store is unavailable when management reads: every record read
  answers `503` with a fixed error code within 5 seconds; the status endpoint
  still answers, with the replica's own last call when the durable value
  cannot be read.
- A model later gains a write-capable tool (#170): its tool calls appear as
  ordinary tool-call rows; the record is never the audit trail of the write.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-036**: Metadata recording MUST default off and be off in every
  checked-in environment, including `int`. While off, no new record access,
  resources, permissions, writes, privacy exposure or cost may result.
  Existing caller, history and admission behavior and retention must be
  preserved, including previously stored ordering evidence. No new ordering
  fields may be introduced by an off-mode turn. Valid authorized record
  reads return `503` without store access. Status uses local observations.
  Prove these properties for missing and invalid settings, fresh installs,
  upgrades and rollback. The separate audio feature is unchanged.

**Record content and lifecycle**

- **FR-001**: The runtime MUST create exactly one conversation record per
  admitted conversation: on the open request or first turn of a text
  conversation, and when a voice session reaches `ready`. A text turn after
  an idle close or a runtime-restart end MUST reopen that record instead of
  creating a new one; a text turn after a goodbye MUST NOT create or change a
  record (FR-009). These continuation rules apply to retained records.
  Recording MUST order continuations behind known pending creates, recheck
  a miss off the chat path within FR-026's bounds and apply the turn once
  if found, subject to FR-009. Only positive evidence of absence (such as
  observed expiry) permits the missing-record metric alone. Repeated misses
  are not proof. If still uncertain at deadline, count one unresolved drop
  instead. Verify uncertain history against its authoritative version
  off-path before allowing a continuation to modify the record, even for
  long or failed turns. Apply the same deadline and uncertainty rule,
  without extra history writes. Never disrupt chat, backfill, recreate
  or use shared record receipts.
- **FR-002**: A record MUST hold: id (the conversation or session id), schema
  version, status (`active` or `ended`), start time, end time, length in
  seconds, channels, channel switches with offsets, start revision id and
  number, revisions used (at most 8), origin, entry agent, current agent,
  current community, first community after Routing, handovers, tool calls,
  interrupt count and interrupt offsets, end reason, outcome, truncated flag,
  the time of its last checkpoint and, for a text conversation, the end of its
  last reply, failed turns (offset and public error code or lost client) and
  the offsets at which it was reopened. Optional opaque run and item ids MAY be
  stored for `simulated_caller` and `quality_run` origins (#126).
- **FR-003**: The origin MUST be one of `console_test`, `simulated_caller`,
  `quality_run` or `production`. Conversations admitted through the Test Lab
  (today's Test page) MUST be recorded as `console_test`.
- **FR-004**: The runtime MUST limit periodic checkpoints to one per ten
  active seconds per conversation and write one final per active interval.
  In addition it MUST immediately submit asynchronous writes on each text
  transition between running and waiting, even within ten seconds. Reads
  MUST reflect committed transitions as they become visible, never treating
  enqueue as commit. No per-event writes for ordinary conversation events.
- **FR-005**: A handover row MUST list from agent, to agent, path (`peer`,
  `direct`, `routing`, `lifecycle`), result (`applied` or the refusal reason)
  and offset from the start.
- **FR-006**: A tool-call row MUST list tool id, action name, start offset,
  duration in milliseconds and outcome (`ok`, `error`, `timeout`, `denied`).
- **FR-007**: Each speech interrupt in a voice conversation MUST increment the
  interrupt count and add its offset.
- **FR-008**: A record MUST hold at most 256 event rows and at most 32 KiB.
  Beyond either limit, counts MUST stay correct, further rows MUST be dropped
  and the record MUST be marked truncated.
- **FR-009**: When a conversation ends, the record MUST be finalized with
  status `ended`, end time, length, an end reason and exactly one outcome. End
  reasons MUST cover at least voice `stopped`, `inactivity`, `time_limit`,
  `ended_by_server`, a voice public error code, a lost voice client, text
  `goodbye`, text `idle` and a runtime restart. A text conversation ends on
  goodbye, when no new turn arrives within the revision's idle timeout after
  the last reply (an idle close), or by the runtime-restart rule. Between turns
  a text record stays `active`. A text turn that fails with a public error
  code or loses its client MUST NOT end the record; the record MUST list the
  failed turn's offset and public error code (or lost client). For text, the
  end of the last reply is the end of the last turn: its last reply event or,
  when the turn failed, its final error event or the moment its client was
  lost. An idle close sets the end time to the end of the last reply. A text
  turn after an idle close or a runtime-restart end MUST reopen the record:
  status `active`, end time, length, end reason and outcome cleared, start
  time kept, new rows appended; it is finalized again at its next end. A text
  turn after a goodbye MUST NOT change the record; it counts only in a
  content-free metric (FR-027). Length MUST be the sum of the record's active
  periods, each from the start or the earliest admission in that reopened
  period to the following end time, regardless of commit order, so
  neither the time a record was closed nor the final idle wait counts. The
  30-second runtime-restart rule applies only while a voice session or a text
  turn is running.
- **FR-010**: The outcome MUST be derived from content-free facts, first match
  wins: **error** (a voice session ended by a public error code or a lost
  client, a text record whose last turn failed with a public error code or
  lost its client, or a runtime restart; an earlier failed text turn followed
  by an answered one does not count);
  **tool_timeout** (the last work item ended by a tool deadline, or the work
  deadline was exceeded during a tool call, with no later answer); **advisor**
  (human transfer; never produced until #171); **ended_at_routing** (Routing
  handed over to Goodbye before any community agent answered); **caller_left**
  (the caller ended by stop, hang-up or inactivity while work ran or before any
  community agent answered); **resolved** (a community agent answered the last
  request and the conversation ended normally); **unresolved** (none of
  the preceding rules matches). Preserve the actual end reason independently.
  A delayed community answer counts toward whether any community answered,
  including when recalculating an idle or restart outcome, without replacing
  newer position or last-turn facts. No outcome claims the caller's goal was met.
- **FR-011**: `channels` and `switches` MUST exist in the record; they hold one
  channel and no switches until #121 enables switching, after which every
  switch and its offset is recorded.
- **FR-012**: A record MUST NOT contain any transcript, audio, prompt, tool
  argument or result, model output, permit, actor or tenant id, IP address,
  phone number or token, and MUST NOT carry any caller or owner identifier.
  Agent, community, tool and revision ids are configuration and MAY be stored.
- **FR-034**: Records are operational metadata, not an audit trail: they can be
  dropped, truncated and deleted by retention. The contract and documentation
  MUST say so and MUST NOT present records as the audit of any action,
  including the write-capable tools of #170, whose audit trail Principle II
  requires separately.
- **FR-035**: Recording MUST NOT change any prompt, instruction, tool
  definition, routing or handover rule, or any event or answer sent to the
  caller. The existing conversation tests MUST pass with their assertions
  unchanged with recording enabled, disabled and failing.

**Retention and storage**

- **FR-013**: The runtime MUST own the record store; management MUST read
  records only through the runtime's read interface. The store MUST stay in
  the runtime's region.
- **FR-032**: The record store MUST be encrypted in transit and at rest. Only
  the runtime's workload identity MAY access its data, limited to reading and
  writing records and last calls; no other service and no person has standing
  data access.
- **FR-014**: Each record MUST be deleted automatically when its retention
  expires: 90 days for origin `production` and 30 days for the test origins
  (`console_test`, `simulated_caller`, `quality_run`), each configurable per
  environment. Retention MUST run from the last successful record write,
  including transitions and resumes, so a reopen extends it. No read MUST
  return an expired record. Extending retention MUST NOT extend that of any
  other data, including identifiable evaluation data (#126, #139), which keeps
  its own rules.

**Read interface (management only)**

- **FR-015**: The runtime MUST publish a versioned contract for record reads
  (version 1.0.0) with four reads: list, single record, aggregates and live.
  Later additions (per-turn timing in #125, switch events in #121) are
  additive minor versions.
- **FR-016**: Every record read MUST require the same management workload
  authentication as the status endpoint and answer `401` or `403` with a fixed
  error code otherwise.
- **FR-017**: The list read MUST accept a range of at most 31 days and optional
  filters (origin, channel, outcome, community, revision, agent id, tool id,
  record id), return at most 100 records per page, newest first, with a
  continuation token. A record falls in a range by its start time, and the
  list includes active records. Both list and aggregate filters MUST match
  retained metadata only: visited agents and communities (not refused
  targets), recorded tools and retained revisions. Each response MUST flag
  possible incompleteness if truncation could hide a match, even if no
  matches are returned. Unfiltered reads MUST NOT signal this limitation.
- **FR-018**: The list and aggregates reads MUST return every origin unless
  the caller passes an origin filter; each consuming screen chooses and shows
  its own default filter.
- **FR-019**: The single-record read MUST return the full record, or `404` with
  a fixed error code for an unknown or expired id.
- **FR-020**: The aggregates read MUST accept a range and a bucket of `5m`
  (range up to 24 hours), `hour` (up to 31 days) or `day` (up to 366 days) and
  the same filters as the list. Each bucket and the whole range MUST hold
  counts by channel, channel switches, counts by outcome, counts by first
  community after Routing, and interrupts. Each record counts in the bucket of
  its start time. Active records count in the totals and by channel; only
  ended records count by outcome, so outcome counts can add up to less than
  the total. Unfiltered totals MUST remain exact despite truncation; apply
  FR-017's flag to filtered aggregates. A range or bucket outside the limits
  MUST answer `400` with a fixed error code.
- **FR-021**: Percentiles (p50, p95, p99) of per-turn values, once #125 adds
  them, MUST be computed by the runtime over all turns of each bucket and of
  the whole range; a range value MUST never be an average of bucket values.
- **FR-022**: The live read MUST return every live record: an active voice
  session or running text turn with liveness evidence (start, resume,
  running transition or checkpoint) in the last 30 seconds, or an
  active text conversation waiting for its next turn whose idle timeout has
  not passed since its last reply. Each has id, channel(s), current agent,
  current community and start time.
- **FR-023**: Invalid requests (range, bucket, filter, continuation token) MUST
  answer `400` with a fixed error code and no data.
- **FR-033**: When the record store is unavailable or does not answer within 5
  seconds, every record read MUST answer `503` with a fixed error code and no
  partial data. The status endpoint MUST keep answering and fall back to the
  replica's own last call when the durable value cannot be read.

**Durable last call**

- **FR-024**: When a real call to the text or voice model ends, the runtime
  MUST update the local time/outcome pair immediately and persist it when
  eligible, at most once per model per minute per replica. During cooldown
  it MUST retain the newest pending pair and flush it at the next eligible
  instant even if no further call arrives.
- **FR-025**: The status endpoint MUST return the newest known local or
  committed pair in `lastCallAt` and `lastCallOutcome` without schema changes.
  After a restart, status converges to the latest committed pair without a
  restart or manual step. Until replication reaches the reading replica, it
  may show an older committed pair; no particular read is guaranteed fresh.
  Writes stay conditional and never replace a newer committed pair. An
  unflushed update may be lost.

**Resilience, telemetry and operations**

- **FR-026**: Record writes MUST be asynchronous and off the realtime path,
  with a bounded buffer, bounded retries and a 2-second budget per write. When
  the buffer is full, checkpoints MUST be dropped before final records. A
  conversation MUST never wait for, or fail because of, a record write.
  Prioritize liveness updates by earliest expiry, allowing for dispatch,
  commit and propagation before the previous 30-second deadline. After
  the store recovers, writes MUST resume within 30 seconds without a restart or
  manual step; dropped records are not backfilled.
- **FR-027**: The runtime MUST emit fixed, content-free events
  `conversation_record.write` and `conversation_record.read` that follow the
  shared structured log schema and carry the correlation and trace ids of the
  conversation or request where available, and metrics for written, dropped
  and failed records, late turns after goodbye and, separately, continuations
  with a confirmed missing record (once per turn, no identifier). Unresolved
  continuation drops count as drops only, not missing records or outcomes.
- **FR-028**: For activation, an alert on sustained record drops MUST exist with a documented
  threshold, an owner and a runbook entry.
- **FR-029**: For activation, the record store, its access for the runtime
  only, and its retention settings MUST be provisioned as infrastructure as
  code. A disabled installation MUST NOT provision these or a drop alert.
- **FR-030**: Maintained documentation MUST describe the record model, the
  write and read paths, the read contract, security
  (including the records' collection, access, retention, deletion and
  residency rules, and that records are not an audit trail), capacity and
  cost per conversation, monitoring and a record store runbook. It MUST show
  three Mermaid diagrams, each with an `accTitle` and an `accDescr`:
  - a write-path sequence diagram: conversation events go to an in-memory
    recorder, then a bounded buffer, then asynchronous transition, checkpoint
    and final writes to the record store, with the drop path when the buffer is full or
    the store fails;
  - a read-path sequence diagram: management calls the runtime, the workload
    check runs, then the list, single record, aggregates and live reads answer;
  - a state diagram of the record lifecycle: `active` to `ended`, labelled
    with the end reasons, and `ended` back to `active` when a text turn
    reopens the record after an idle close or a runtime restart (never after
    a goodbye).

  The diagrams go in `docs/architecture.md` and
  `docs/conversation-endpoints.md`. At a glance, a reader sees where a record
  is created, that writes never block a call, and how management reads
  records.

**Verification**

- **FR-031**: Automated tests that run in CI MUST cover outcome rules,
  truncation and percentile computation (unit); both conversation endpoints
  writing records, including the text idle close, its end time, failed text
  turns, the reopen after an idle close or a runtime restart, the unchanged
  record after a goodbye, the length of a reopened record, retention from the
  last write, and the start-time range and bucket rules and the live read for
  voice and text, committed short-turn transitions, pending vs missing
  records and model restart before/after flush (integration); the read
  contract including filtered incompleteness on the runtime
  and on management's client (contract); a privacy scan of records and record
  events (sensitive-data exclusion); correlation ids on record events;
  unchanged conversation behaviour (FR-035); and load and failure behaviour
  with a slow, failing and recovering store using test doubles.

### Key Entities *(include if feature involves data)*

- **Conversation record**: one per conversation; id, schema version, status,
  times, length, channels, switches, revisions, origin, agents and communities,
  handover rows, tool-call rows, interrupts, end reason, outcome, truncated
  flag, last checkpoint time and, for text, the end of the last reply,
  failed-turn rows and reopen offsets. Content-free.
- **Handover row**: from agent, to agent, path, result, offset.
- **Tool-call row**: tool id, action, start offset, duration, outcome.
- **Failed-turn row** (text): offset, public error code or lost client.
- **Channel switch**: from channel, to channel, offset (filled after #121).
- **Origin**: `console_test`, `simulated_caller`, `quality_run`,
  `production`.
- **Outcome**: `error`, `tool_timeout`, `advisor`, `ended_at_routing`,
  `caller_left`, `resolved`, `unresolved`.
- **Aggregate bucket**: start time, size, counts by channel, switches, counts
  by outcome, counts by first community after Routing, interrupts, and
  (after #125) percentiles.
- **Model last call**: model (`text` or `voice`), last call time, outcome.

### Constitution applicability

Checked against constitution 3.0.0. Principles not listed (I, III, V, VIII,
X–XVI) apply as usual through FR-013, FR-026, FR-029, FR-030 and the process.

| Principle | Applies to this feature | How the spec meets it, or what is out of scope |
| --- | --- | --- |
| II. Security-First Engineering | Yes: data protection, authentication, least privilege, encryption | Content-free records (FR-012), management-only reads (FR-016), store access for the runtime only, encrypted (FR-032), privacy scan (FR-031, SC-002). Records carry no audio, transcript, prompt or model output. |
| II. Write-capable tools clause | No: no tool can write today, and this feature adds none | The audit trail of every attempted, refused and executed write belongs to #170 (rules in #120). Records are never that audit (FR-034); write outcomes in records, if wanted, come later as an additive minor version. |
| IV. Bounded Services | Yes | Runtime-owned store, versioned read contract (FR-013, FR-015). |
| VI. Scalable Real-Time Call Handling | Yes: recording runs in every conversation | Capacity and latency (SC-003, SC-004), availability (SC-008), recovery (SC-009) and cost per conversation (SC-010), demonstrated by CI load and failure tests with test doubles (FR-031). Demonstrating them on a deployed environment is required before the first production release, which is out of scope. |
| VII. Structured Logging and Monitoring | Yes | Fixed events with correlation ids, metrics, alert with threshold, owner and runbook (FR-027, FR-028); correlation and sensitive-data exclusion tests in CI (FR-031). An alert-delivery test is required for production call paths before the first production release, which is out of scope. |
| IX. Test-First Verification | Yes | Every FR has acceptance scenarios; the required tests run in CI (FR-031). |
| XVII. Accessible Frontends | No: this feature has no frontend | WCAG 2.2 AA belongs to each consuming screen's journeys (#133, #135, #143, #147–#149, #161, #173, #174). The documentation diagrams still carry an `accTitle` and `accDescr` (FR-030). |
| XVIII. Evaluated Agent Behavior | No: recording changes no prompt, instruction, tool or routing (FR-035) | No evaluation or manual Test Lab check is required. Records support evaluation through the origin and opaque run and item ids (#126, #139), but they are not evaluation results; the suite belongs to #119 and #126. |
| Architecture: sensitive content rules | Records hold none of the listed content | Their collection, access, retention, deletion and residency are documented anyway (FR-030). |

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In healthy-store integration tests, 100% of newly admitted text
  and voice conversations produce one record that ends with exactly one outcome.
- **SC-002**: The privacy scan finds zero forbidden values in records from all
  integration and load tests.
- **SC-003**: Balance 50 voice and 50 text sessions across two replicas.
  Each lasts 50 seconds; replace one of each per second. Each text session
  has four waiting/running cycles and a final goodbye. All record writes
  combined, including immediate transitions and retries, MUST stay at or
  below 20 in every rolling second with zero healthy drops. Seven cycles
  are a separate overload test of bounded, counted recording loss and caller
  isolation under the same cap, never a passing steady-state workload.
  Compare actual caller events, output, model submissions and completion
  with recording disabled, including the voice WebSocket path.
  Measure bursts of 100 simultaneous starts and 100 simultaneous ends
  separately; each MUST drain within 20 seconds with zero healthy-store drops.
  For each recording mode compare five matched runs against disabled. The
  median paired increase in p95 latency MUST be ≤3 ms/turn and ≤0.1 ms/frame.
  Report dispersion and fail if either increase cannot be measured.
  Before first activation, also meet both budgets with production-representative
  evidence: the deployed managed services, two replicas and this workload.
  Test doubles cannot provide it.
  For this inactive increment only, the enabled latency evidence may move
  to first activation **only after** #287 enforces the replacement checks.
  Until then all existing required checks and T065 still block merge.
  Require all 25 pairs on each of Windows and Linux for the exact candidate;
  failed, missing, skipped or stale evidence cannot qualify. Correctness,
  parity, exact loss, privacy, security, compatibility and rollback always
  remain merge requirements.
- **SC-004**: A list page answers in under 1 second and a 7-day hourly
  aggregate in under 2 seconds, at the 95th percentile.
- **SC-005**: With the record store failing or slowed beyond the write budget,
  100% of conversations complete as they do with a healthy store, and every
  dropped record is counted. For overload and these store failures, reconcile
  the metric exactly against independently observed lost logical work;
  superseded periodic checkpoints are not losses.
- **SC-006**: After restart with a readable store and no new calls, status
  converges to each model's latest committed time and outcome once that
  commit is visible to the reading replica; an earlier read may show an older
  committed pair. Verify both loss before the trailing flush and recovery
  after it commits.
- **SC-007**: No read returns a record after its retention, counted from its
  last write, has expired.
- **SC-008**: In healthy integration, steady and burst qualification, each
  newly admitted conversation has one record finalized once per ended
  active interval and zero drops. Any unresolved drop fails qualification.
  Exercise overload and injected failures separately. With the store
  unavailable, every record read answers `503` within 5 seconds and the
  status endpoint still answers.
- **SC-009**: After the record store recovers from an outage, record writes
  resume within 30 seconds without a restart or manual step. A voice session
  or text turn left running by a runtime restart is no longer live, and reads
  report it as ended with outcome `error`, once 30 seconds pass without new
  liveness evidence (FR-022); committed waiting text stays live until
  its idle timeout passes after its last reply. Under qualified healthy load
  the next evidence for a session that remains running MUST be visible to
  readers and sweeps on both replicas strictly before the previous evidence
  expires at 30 seconds. A missed deadline fails qualification.
- **SC-010**: Recording adds no model call or token. Allow one create per
  conversation, one resume per reopen, one final per active interval, at
  most one periodic checkpoint per ten active seconds, one write per
  running/waiting transition and one necessary extra waiting snapshot per
  interval if not already covered. Each write is at most 32 KiB. Each
  model has at most one last-call write per minute per replica. Report
  per-conversation cost and retry attempts separately in the capacity
  documentation; retries still count toward SC-003.

- **SC-011**: Before merge, compare every environment and prove FR-036
  offline, then reconcile desired and existing state through the authorized
  process. Unknown or destructive changes block promotion. Before activation
  require current qualification, independent domain reviews and distinct
  human authorization for the environment and audience. Any affected live
  operation or isolated trial needs its own prior authorization and applicable
  reviews. Merge, publication and offline tests grant none of these.

## Assumptions

- Every conversation today is a console test started with a manager's permit;
  there is no production client yet, so `production`, `simulated_caller` and
  `quality_run` are accepted origins that the Test page never sets.
- Records carry no identity at all, not even a hashed owner key; "my tests"
  filtering is not offered. Adding it later needs its own reviewed change.
- "Resolved" is a content-free proxy (a community agent answered the last
  request and the conversation ended normally), not proof the caller's goal
  was met.
- Consumers hide advisor figures until #171 produces the `advisor` outcome.
- History remains separate from records. The existing text history save
  may carry content-free goodbye and predecessor ordering metadata. Existing
  conditional admission operations may carry bounded ordering for unsaved
  predecessors only through the pending-work window, not record receipts.
  No new conversation content, record backfill, history retention change
  (30 days) or caller dependency on record storage is permitted.
- Management's browser-facing endpoints for the screens, export formats,
  per-turn timing (#125), channel switching (#121), evaluation-run linkage
  beyond origin and opaque ids (#126), the advisor outcome's source (#171) and
  content-based insights (#174) are out of scope.
- Also out of scope, from the constitution re-check: write-capable tools and
  their audit trail (#170, #120); accessibility of the consuming screens
  (their own issues); the evaluation suite, judges and their results (#119,
  #126, #139); and the deployed load, failure and alert-delivery tests
  required before the first production release (Principles VI and VII).
- Today no production client and no telephony exist, so the VI targets cover
  the record store and the conversation endpoints only.
