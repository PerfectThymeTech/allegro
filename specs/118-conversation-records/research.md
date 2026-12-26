# Design decisions: conversation records (#118)

Evidence is from the existing implementation, not deployed measurements.
The [specification](spec.md) controls behavior. Where two requirements pull
in different directions, the proposed interpretation needs human analysis.

## R1. Observe at the decision, not at the transport

**Decision.** Bind a small, synchronous, non-throwing observer to each
admitted executor. Use `TextConversationService.run` and `_open` in
`code/backend/src/caller_runtime/services/text_conversation.py` after
`runtime.start`, not the request body. A history lookup can reject a foreign
id or replace a legacy conversation with a fresh id. The executor closes
after *each* turn; it is not the record lifetime. In `api/voice.py` start
only at `ready`, use the slot session id, and finalize once across the
normal end, disconnect, exception and cleanup paths.

**Rationale.** `services/admission.py` chooses the snapshot, initial agent
and effective idle seconds; `services/conversation_policy.py` knows the
applied and refused destinations. `services/conversation.py` knows whether
work was answered, a capability call was outstanding at deadline, and
speech was actually interrupted. Time the configured action around the
policy capability operation (including denials); classify errors from
`adapters/capability_client.py` once, not once per transport attempt.

**Rejected.** Replaying `HistoryEntry` would expose tool inputs and model
outputs and miss failed turns; scraping the bounded `observability.py`
events loses data and confuses attempts with decisions. Neither source is
an audit log. No model, tool, policy, audio or caller protocol change.

## R2. One runtime-owned store, not one per consumer

**Decision.** Add `conversation-records` to the private, regional serverless
Cosmos SQL account in `code/infra/terraform/modules/data-store/main.tf`.
Use `/id`, item TTL, one document per record and two reserved model ids.
Use `adapters/azure_clients.py` managed credentials and async Cosmos, with
separate bounded record concurrency and retry policy. Extend the container
allowlist, not management's credentials. Use a container-scoped custom SQL
role for metadata, point reads, create, replace and query (include the
Cosmos-required query feed permission); no delete or account-wide grant.

**Rationale.** As with `adapters/text_history_repository.py`, a conditional
create/replace fences races. The id alone addresses a resume on any replica,
even months after the start. Cosmos session consistency is not a global
read barrier: use conditional writes and verify convergence, never assume
an immediately consistent read on a different replica.

**Rejected.** `/ownerKey` violates privacy. Day partitions make id lookup
and uniqueness depend on another index/write and risk hot partitions.
Sharing the existing Built-in Data Contributor assignment would permit
deletes. A new database, durable event stream or rollup store adds access,
retention, correction-on-reopen and cost obligations before there is load
evidence to justify it.

## R3. Bounded snapshots with conditional reconciliation

**Decision.** Submit create, resume, each running/waiting transition and
finalization immediately to the runtime lifespan worker. Coalesce only
periodic checkpoints. While waiting between text turns use the
idle seconds pinned by the last turn, not the revision current at sweep
time. Query due documents every five seconds; independently derive effective
state on every read and resume, so sweep delay cannot change results.
Use `lastCheckpointAt` as restart end and the last turn end as idle end.
Retain start plus the seven most recent other revisions on overflow.

**Rationale.** Multiple turns can be shorter than ten seconds or execute
on different replicas. Merge turn contributions, not entire stale copies.
Deferring a waiting transition can misclassify a completed short turn as
a restart. Enqueue is not durability: a crash before commit can still lose
the update. Budget transitions and repeated ends explicitly (SC-010) and
include them in the shared rate test (SC-003). Two state changes per extra
turn mean that session turnover alone cannot predict write demand. In
SC-003's staggered 50 s mix, two creates, two finals, four voice checkpoints
and eight text transitions give nominal demand of 16 writes/s before
retries. Seven cycles give 22/s, so use that case to test overload, not
steady capacity. These are calculations, not measurements.

Prioritize liveness by expiry: a checkpoint due at +10 s cannot use the
entire 20 s queue allowance and still propagate before +30 s. Test
visibility on both replicas rather than assuming commit is sufficient.

Order behind known pending creates and recheck misses off-path within
the existing retry budget. Session consistency (R2) means even repeated
misses cannot prove absence. Apply a found turn once; reserve the missing
metric for positive evidence. Count uncertainty at deadline as a drop,
never a reason to backfill from history. Shared creation receipts would
add writes and retention obligations without improving chat availability.

**Rejected.** Sticky routing cannot recover state after restart. A write
for each event violates FR-004. Awaiting a record read or flush inside
admission, cleanup or a frame loop makes observability a call dependency.

## R4. Query retained records; aggregate before responding

**Decision.** Index discriminator, times, status and filter fields, with
composite descending `(startedAt,id)` for deterministic keyset paging.
Use a versioned query-bound cursor and parameterized queries, not raw
Cosmos continuation tokens. Stream only necessary columns across partitions
to the runtime, reduce by UTC bucket and whole range, and measure RU, row
count, time and saturation. Apply effective expiry and lifecycle before
outcome filtering. Use nearest-rank order statistics over synthetic samples
for #125's extension point.

**Rationale.** A filter or bucket can change after reopen. Indexed projections
avoid reading event bodies for unfiltered counts. Match retained metadata
only. Check for possible omissions before discarding nonmatches, since
even an empty page can hide a match. A separate membership index would
add unbudgeted writes and independent expiry obligations. The region's throughput,
physical partitions and query fan-out must be measured before production.

**Rejected.** Browser-side aggregation, averaging percentiles, grouping
only the first result page and `OFFSET` walks give incorrect or unstable
results. No per-turn data exists in 1.0.0, so no fabricated timing values.

## R5. Durable last call is not a reachability probe

**Decision.** Keep the local pair in `adapters/status_probe.py`. Persist
the first real call promptly, then the newest dirty pair when the next
60-second slot opens, even without another call. Compare timestamps under
ETag; status reads the newer local or persisted pair. Use the real text
observer in `adapters/foundry_text.py`; `adapters/gpt_live.py` currently
reports successful connection at `session.started`, not session termination.
Observe the terminal real session result once, including failed starts,
separately from handshakes and non-billable `check()` probes.

**Rationale.** Existing `api/status.py` and the strict client in
`code/management/management_app/adapters/runtime_status_client.py` already
agree on the fields. A second call inside the minute can be lost on a crash;
recovery converges to the latest committed pair (see Freshness below), not a
newer local observation.
A strict immediate guarantee conflicts with the cap.

**Freshness (2026-12-22 decision).** The account uses Session consistency
(R2). A restarted replica's new client has no session token, so its first point
read can return an older committed pair until replication reaches it.
@marvinbuss chose eventual freshness: status converges on later reads
without a restart. ETag-conditioned writes reject a pair based on that stale
read, so stored state never moves backwards. The local pair still wins when it
is newer. Rejected: a primary-only read through a stored procedure, which needs
a new permission, and a stronger account consistency.

**Rejected.** Per-call writes break FR-024. Replica-local state or deriving
last use from expiring conversation records cannot answer after restart
or distinguish individual model failures.

## R6. Operational evidence

**Decision.** Route fixed structured events to the existing console log
path and a scheduled Azure Monitor query. Count drops in distinct five-minute
windows, not failures later recovered. Use the existing owner, action group
and monitoring runbook link. Exercise bounded failure and recovery in CI
using doubles; qualify Azure separately before production.

**Rationale.** `code/backend/src/caller_runtime/metrics.py` does not
implicitly export counters. The `modules/monitoring` query alerts already
parse `ContainerAppConsoleLogs_CL` every five minutes over fifteen minutes.
`docs/capacity.md` identifies `int` as a five-slot test environment, not a
100-call benchmark.

**Rejected.** Alerting on the in-memory metric alone cannot notify operators;
adding a synchronous exporter or logging whole snapshots risks latency and
content exposure.

## R7. Ordering without waiting for record storage

**Decision.** The maintainer chose history metadata, bounded off-path
freshness verification, short-lived admission ordering for unsaved turns
and actual WebSocket qualification with test-only admission. See the
[order contract](contracts/text-order.md). History loads before reservation
in `TextConversationService.run`; verify only after admission. An existing
successful ETag-conditioned save proves the loaded version current at save.
Otherwise a partition-scoped read-only Cosmos stored procedure returns only
ordering metadata and freshness, never entries. Microsoft documents that
[stored procedures read strongly on the primary](https://learn.microsoft.com/en-us/azure/cosmos-db/stored-procedures-triggers-udfs).
This is a database projection, not a second conversation service.

**Rejected.** [Session consistency](https://learn.microsoft.com/en-us/azure/cosmos-db/consistency-levels)
cannot prove freshness by repeated reads from a different client. Waiting
for save alone loses long-running and failed turns. Failed turns never save,
so a history-only chain cannot account for all predecessors. A fixed grace
period is not proof. Replacing a goodbye changes `_ts` and expiry even if
the outcome is identical. A standalone frame parser cannot prove endpoint
parity; recorder counters cannot independently verify their own accuracy.

## R8. Inactivity is a release boundary, not a latency pass

**Decision.** Apply the [approved delta](https://github.com/PerfectThymeTech/allegro/pull/182#issuecomment-7890677662)
and keep [#287](https://github.com/PerfectThymeTech/allegro/issues/287) open.
Prove fresh-off, upgrade and rollback behavior independently. Reject
destructive transitions rather than treating disablement as deprovisioning.

**Evidence.** At `cde8eb49` the `int` input enabled metadata and the data
store and monitoring modules declared resources unconditionally. The
runtime flag alone could not prevent those changes. `ci.py` still runs
the full backend suite, including `test_paired_latency_and_caller_parity`;
Ubuntu Native is required by Project checks. Windows qualification is
also required by the accepted target regardless of workflow status.
Existing latency failures remain failures. No deployed-state evidence was
obtained in this offline session.

**Rejected.** A documentation-only hold cannot prevent activation. Removing
resources from a previously applied configuration can destroy data, revoke
access or silently abandon managed state. Neither that approach nor changing
the measurement boundary, budgets, test selection or audio flag is allowed.

## R9. Turn latency budget of 3 ms

**Decision.** @marvinbuss decided on 2026-12-21, in the live session, to
raise the median paired p95 turn budget from 1 ms to 3 ms. For the turn
budget only, this supersedes R8's rejection of a budget change. The frame
budget stays at 0.1 ms. The measurement boundary, five matched pairs per mode,
caller parity, exact loss, reliability and seven-day read tests are unchanged.
The persisted format is unchanged. Merge still needs current results for the
exact revision on Windows and Linux. First activation also needs
production-representative evidence against both budgets.

**Evidence.** Hosted Ubuntu turn medians were 1.275–2.153 ms at `4e183be4`
(job 155044913572), 1.452–2.277 ms at `5f12db66` (156322127012) and
1.348–1.939 ms at `fc4e540c` (157043130378). A local Linux run at `7f24b9b` reached
2.561 ms. Frame medians stayed below 0.02 ms. Successive code-only
optimizations (T063, T065 partials) did not bring the turn median below 1 ms.
In an isolated Windows replay, omitting `releasedTurns` from the existing
authority format saved a median 2.69 ms per turn. The field is required, so a
compact format would first need compatible readers across the runtime,
recovery tools and rollback revisions ([capacity](../../docs/capacity.md#caller-and-read-latency)).

**Rejected.** Changing the stored format now, removing or moving the test,
relaxing the frame budget, excluding modes or samples, and treating test
doubles as production evidence.

## R10. Release finished model runs

**Decision.** Clear the Agents SDK's sandbox cleanup hook on a model run once
that run has completed and the executor drops it. The change applies with
recording on and off. It doesn't change what callers, records or the store see.

**Evidence.** The SDK (0.26.0, `agents/sandbox/runtime.py:111-147`) gives every
streamed run a cleanup function that refers back to the same run, even when no
sandbox is used. That loop keeps the run, its agents and its model reply in
memory until the garbage collector finds them. Its pauses then land inside
measured turns.

On local Linux (four CPUs, CPython 3.15.2) the unchanged T065 test ran three
times without and three times with the change, alternating, 75 pairs each:

| Measure | Without | With |
|---|---:|---:|
| Sides with a turn holding more than 2 ms of collector pauses | 117 of 150 | 9 of 150 |
| Pairs above 3 ms | 10 of 75 | 4 of 75 |
| Largest pair | 6.22 ms | 3.45 ms |

CI runs this test together with the whole suite, which leaves more in memory
for the collector to scan. Three more alternating runs of each kind, with all
1,926 tests collected and only this one run, gave:

| Measure | Without | With |
|---|---:|---:|
| Runs that failed the test | 2 of 3 | 0 of 3 |
| Highest median of a mode | 3.73 ms | 1.53 ms |
| Pairs above 3 ms | 23 of 75 | 8 of 75 |

This doesn't qualify T065. Only the hosted Linux and Windows runs on the exact
revision can.

**Rejected.** The SDK's public `release_agents()` doesn't break the loop and
left the garbage unchanged. Tuning or freezing the garbage collector would
affect the whole process and only move the pauses. Changing the budget, the
test method or the stored format stays rejected (R9).
