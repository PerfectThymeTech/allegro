# Validating conversation records

This is the validation procedure **after implementation**, not evidence
that #118 has shipped. Run from the repository root with the locked tools,
application and browser environments in [development setup](../../docs/development-setup.md).
Use fake credentials, clock, models and shared conditional store from the
test fixtures. No live caller, Azure credentials or production data.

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
   A post-goodbye turn changes only the late-turn metric. Exercise short
   turns, revision changes, duplicate and stale writes and a racing sweep.
2. **Voice.** Compare refused admission, ready, handover refusal then
   application, tool timeout then answer, real interruption, stop and
   lost client. No record before ready. For a running session or turn,
   stop checkpoints; at age 30 s live excludes it and other reads show
   restart/error. Resume text only. Replay the outcome decision table,
   including the human resolution of uncovered terminal paths.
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
5. **Access and expiry.** Missing/incorrect workload → 401/403; malformed
   range, filter or cursor → 400. Advance past each TTL from last write
   while simulating delayed deletion: detail → 404, no list/live/count
   leakage. Reopen extends only the record window. No raw exceptions.
6. **Status.** Complete real-model doubles on two replicas; a non-billable
   probe must not change either pair. Race older and newer writes, restart
   after flush, and separately restart within cooldown. Check write counts,
   status schema, agreed freshness and local fallback.
7. **Load and failure.** Compare identical seeded traffic with recording
   disabled, healthy, delayed >2 s, failing and recovering. Use 100
   concurrent synthetic conversations, both staggered and synchronized,
   reporting writes per rolling second, queue peak, end-to-end turn/frame
   p95 against repeated disabled runs, drops by type, retry attempts and
   stored bytes per conversation. Compare every caller event, answer and
   model call count. Verify checkpoint-first eviction, no healthy losses,
   503 within five seconds on all four reads without partial data, status
   still available and resumed writes within 30 s. Benchmark ≥100 queries
   per shape over seven days of seeded traffic (100 records/hour); report
   p95 list <1 s and hourly aggregate <2 s. Record dataset, clock,
   measurement noise, operation counts and synthetic vs measured cost.

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

Require green application, tooling, Terraform and documentation checks.
Inspect mock plans for partition/index/expiry, only runtime data access,
private endpoints and the owned drop alert. Before production require
reviewed Terraform plan, deployed RU/cost and latency evidence, failure and
alert-delivery exercises, privacy/security review and rollback rehearsal.
Never treat doubles as proof of regional capacity or alert delivery.
