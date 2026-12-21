# Validating conversation records

This is the validation procedure **after implementation**, not evidence
that #118 has shipped. Run from the repository root with the locked tools,
application and browser environments in [development setup](../../docs/development-setup.md).
Use fake credentials, clock, models and shared conditional store from the
test fixtures. No live caller, Azure credentials or production data.

**Merge checks for FR-036 / SC-011.** Compare all checked-in environment
inputs, defaults, unbound upgrades, invalid candidates and rollback against
the prior configuration. Expect no metadata access, provider activity for
records, new writes, grants, alert, store, projection or new cost. Preserve
normal text history and admission updates and independent voice audio.
Compare mock fresh-off and enabled plans; require a safe stop rather than
deletion or replacement of previously managed records. A maintainer must
separately reconcile existing state before merge. Do not infer absence from
an empty mock. Keep all commands below, including T065, mandatory until
the replacement is enforced under [#287](https://github.com/PerfectThymeTech/allegro/issues/287).

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --directory code/backend --locked pytest tests/unit tests/contract tests/integration tests/load -k 'record or last_call or status or route_inventory'
uv run --directory code/management --locked pytest tests/contract -k 'record or status'
uv run --project code/tools --locked pytest code/tools/tests/test_cosmos_contract.py code/tools/tests/test_application_settings_contract.py
```

Compare with the [OpenAPI source](contracts/conversation-records.openapi.json)
and [state rules](data-model.md). Verify both apps against the same
implementation-owned copy under `code/contracts/`.

1. **Lifecycle.** Open text at 00:00 UTC, finish a failed retry at +10 s
   and use a 60 s idle timeout. At +50 s it is live; at +70 s it is ended
   with length 10 s, reason `idle`, outcome `error`. Resume at +100 s on
   another replica, answer through a community and close normally at +115 s.
   Expect the same id, bucket, failure row, length 25 s and `resolved`.
   A post-goodbye turn changes only the late-turn metric. Exercise revision
   changes, duplicate and stale writes and a racing sweep. Withhold commit
   on each edge of a two-second turn: verify immediate asynchronous
   submission but no speculative read. Release commits in order and check
   running then waiting on detail/live, including second-replica convergence
   without a periodic checkpoint. Kill the writer after the waiting commit:
   at +30 s expect idle rules, not restart. Repeat with a failed turn.
   Withhold earlier successful and failed contributions across replicas.
   Attempt goodbye first, then a stale or fresh post-goodbye turn before
   its commit. Check the [ordering contract](contracts/text-order.md):
   earlier evidence in the only goodbye version, one late count, no later
   mutation or expiry shift, unchanged chat and counted uncertainty on timeout.
   Repeat the +2 s idle close with +40–41 and +42–43 s turns in both orders:
   expect reopen at 40,000 ms, total 5 s. Merge an earlier community answer
   before and after idle close and expect `unresolved`, not `caller_left`.
2. **Voice.** Compare refused admission, ready, handover refusal then
   application, tool timeout then answer, real interruption, stop and
   lost client. No record before ready. For a running session or turn,
   stop checkpoints; at age 30 s live excludes it and other reads show
   restart/error. Resume text only. Replay the ordered outcome rules.
   A `time_limit` before a community answer with no higher match keeps
   that reason, filters as `unresolved` and increments that outcome once.
3. **Privacy and limits.** Inject distinct synthetic markers for every
   forbidden FR-012 category, including error and denial paths. Scan
   complete persisted documents, responses, events, spans and labels.
   Expect zero leaks. Hit 256/257 rows and 32,768/32,769 bytes separately;
   totals continue after truncation. Try untrusted origin and run ids.
4. **Reads.** From the management test client request
   `GET /v1/conversation-records?from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z&pageSize=100`.
   Seed 101 retained records with tied starts inside that day and one
   exactly at the upper bound. Expect 100 then one, no overlap, null
   final token. Compare detail, `/live` and `/aggregates` (`bucket=5m`
   with the same range) to the fixture. Test all filter intersections,
   all origins by default, empty intervals, UTC edges, bucket maxima and
   one second beyond. Verify range percentiles on unequal synthetic turn
   sets, not an average of bucket percentiles. No timings on the wire.
   Drop the only evidence for a tool or visited agent/community, or add a
   ninth distinct revision to evict an older non-start one. Filter for the
   lost value: expect no match and `potentiallyIncomplete: true` on every
   page and aggregate, including empty results. Check retained visits,
   refused destinations and non-lossy exclusions. Without filters expect
   false and exact totals. Both clients reject missing or non-boolean flags.
5. **Access and expiry.** Missing/incorrect workload → 401/403; malformed
   range, filter or cursor → 400. Advance past each TTL from last write
   while simulating delayed deletion: detail → 404, no list/live/count
   leakage. Reopen extends only the record window. Continue after observed
   expiry: unchanged chat and only one missing-record metric per turn.
   Race a known pending create and a remote create visible on recheck:
   apply once, no missing count or second create. Separately inject
   persistent misses (e.g. dropped create or pre-rollout without evidence)
   and read failures. Within two seconds of dispatch allow at most one
   off-path retry. If still uncertain at deadline, expect one unresolved
   drop per turn, no missing count and unchanged chat. Never backfill,
   create shared receipts or expose raw exceptions.
6. **Status.** Complete real-model doubles on two replicas; a non-billable
   probe must not change either pair. Commit at second 0 and complete a
   newer call at 20. The writer sees the newer pair; another replica can
   still see the committed pair. Restart at 21: recover the first pair.
   In a separate run without restart or more calls, flush at 60 and restart
   after commit: recover the second pair. Race older and newer writes;
   verify newest known pair, one write/model/minute/replica, unchanged
   schema and local fallback.
7. **Load and failure.** Compare identical seeded traffic with recording
   disabled, healthy, delayed >2 s, failing and recovering.
   - Steady: stagger 50 voice and 50 text sessions lasting 50 s, 25 of
     each per replica. Replace one of each per second, alternating replicas
     per channel. Voice checkpoints at +10/20/30/40 s; use short text turns
     with four waiting/running cycles and a final goodbye. For example,
     enter waiting at +2/14/26/38 s and running at +12/24/36/48 s.
     Expect nominal demand of 16 writes/s before retries. Record input
     demand, queue growth and visibility delay. Merge timestamped attempts.
     Require ≤20 in every rolling `[t,t+1s)` including creates, resumes,
     transitions, waiting snapshots, periodic checkpoints, finals (including
     sweeps) and retries. Fail on sustained backlog, any drop (including
     unresolved continuations) or missed expiry. Report retries separately
     from SC-010 writes and bytes per conversation. Exercise multiple short
     intervals in a separate cost test.
   - Overload only: repeat with seven waiting/running cycles (22 writes/s
     nominal). Sustain pressure through saturation. Keep the rolling cap,
     bounded queue, retry and drain limits, count every recording loss and
     compare enabled/disabled voice WebSocket events, streamed output,
     provider submissions and completions with test-only admission. Reconcile
     independent submitted-work and acknowledged-result totals with exact
     drops here and under slow/failing storage, excluding superseded periodic
     checkpoints and duplicate attempts. Never use this run to
     qualify steady state.
   - Liveness: pressure the queue and race reads and sweeps on both
     replicas with a checkpoint due at +10 s. Vary dispatch, commit and
     propagation independently. Require visibility strictly before +30 s
     from prior evidence and no false restart under healthy load. Inject
     visibility at +30 s or later separately to prove the check fails
     even when commit or queue drain was timely.
   - Bursts: measure 100 simultaneous starts and 100 simultaneous ends
     separately from steady state. Require zero healthy drops and drain
     through commit within 20 s of each burst. Report burst peaks separately.
   - Latency: five matched enabled/disabled pairs per mode, same seeds
     and workload, real monotonic timing. Subtract disabled p95 from
     enabled p95 per pair and path. Report all deltas and their spread;
     require median ≤3 ms/turn and ≤0.1 ms/frame. Fail on missing samples
     or insufficient measurement resolution.
   - Compare every caller event, answer and model call count. Verify
     checkpoint-first eviction, zero losses in healthy qualification, 503 within five seconds
     on all four reads without partial data, status still available and
     resumed writes within 30 s. Benchmark ≥100 queries per shape over
     seven days of seeded traffic (100 records/hour); report p95 list
     <1 s and hourly aggregate <2 s. Record dataset, clock, measurement
     noise, operation counts and synthetic vs measured cost.

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

Require green application, tooling, Terraform and documentation checks.
Inspect enabled mock plans for partition/index/expiry, only runtime data access,
private endpoints and the owned drop alert. Before production require
reviewed Terraform plan, deployed RU/cost and latency evidence, failure and
alert-delivery exercises, privacy/security review and rollback rehearsal.
Before first activation, meet both latency budgets with production-representative
evidence ([R9](research.md#r9-turn-latency-budget-of-3-ms)).
Never treat doubles as proof of regional capacity or alert delivery.
