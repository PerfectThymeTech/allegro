# Conversation records

The runtime on-call supports the [record writer](../architecture.md#conversation-records) and
[management reads](../conversation-endpoints.md#conversation-record-reads). The configured
`alerts.owner` owns sustained drop incidents. Keep callers running even if recording fails.
These records are operational metadata, not an audit or a source for replay.

## Deploy and enable

1. Review the environment plan, [data boundary](../security.md#conversation-records-and-model-last-calls),
   retention, backup tier, [capacity evidence](../capacity.md) and action group. Provision
   infrastructure first. Confirm the runtime database has `conversation-records`, partition
   `/id`, TTL enabled (default `-1`), and the descending `startedAt`, `id` composite index.
   Wait for indexing, private DNS and role propagation. Verify the `Conversation Records Runtime`
   assignment is scoped to this container and only the runtime identity. Check for inherited
   grants. Do not add a shared key, management grant or public endpoint.
2. Deploy the [history projection](text-history.md#who-can-read-it) first, then the runtime
   with recording off. Drain older strict readers before enabling writes. Keep compatible
   readers on rollback: old builds reject extended history and authority documents. Never
   delete history or reset admission to downgrade. Verify readiness and caller behavior. Use the existing
   `CALLER_COSMOS_ENDPOINT` and `CALLER_COSMOS_DATABASE`. Set the following inputs under
   `app_environment.application` through the reviewed environment deployment:

   | Input | Runtime variable | Default |
   |---|---|---|
   | `records_enabled` | `CALLER_RECORDS_ENABLED` | `false` |
   | `record_production_ttl` | `CALLER_RECORD_PRODUCTION_TTL_SECONDS` | `7776000` (90 days) |
   | `record_test_ttl` | `CALLER_RECORD_TEST_TTL_SECONDS` | `2592000` (30 days) |

   TTLs must be whole seconds from 1 to 2147483647. They apply on writes, not retroactively.
   Check any shorter retention requirement against existing items before rollout.
3. Enable recording on the runtime replicas. With approved synthetic traffic, start text and
   voice Test Lab conversations. From the management workload verify committed live positions,
   list/detail and aggregate agreement for `console_test`, and one ended record per closed
   conversation. Check that a real provider completion advances status but a probe does not.
   Verify the last committed pair survives a restart in the test environment. Deploy consumers
   only after these checks. Do not use real callers or copy record bodies into tickets.

## Diagnose and recover

- **Drops or slow writes:** follow [monitoring and the workspace query](monitoring.md#conversation-record-drops).
  Check `caller.records` by result, `caller.saturation` for `record_queue`,
  `caller.record.duration` and `caller.dependency.failures` for `record_store`. Compare turn
  cadence, throttling and queue pressure. Fix connectivity, role drift or capacity through
  the environment deployment. While work is due the writer probes recovery every five seconds.
  Verify new writes within 30 seconds of recovery, then a full 15-minute window without drops.
  Escalate missed recovery deadlines or any caller impact. Record the affected time window;
  never backfill from history, retry discarded turns or infer outcomes for missing records.
- **Read errors:** check HTTPS, workload audience and role for 401/403. For 503 confirm
  enablement, private connectivity, index readiness and read pressure. Try a smaller range
  for large responses. An outage is not zero traffic. For 404 check commit lag and retention.
  `potentiallyIncomplete` indicates lost filter evidence, not a storage error.
- **Stale status:** compare real provider completions with the one-minute write interval per
  model per replica. A restart may lose unflushed observations. A failing store read falls
  back to local state independently per model. Reachability alone does not verify persistence.

## Roll back or restore

1. Stop or roll back record consumers first. Set `records_enabled` to `false` on the current
   runtime through the reviewed environment deployment before rolling back any runtime revision.
   Drain conversations on the outgoing revision and allow the writer's bounded shutdown to
   finish. Count any discarded work as loss. Verify text and voice caller continuity,
   readiness and `/v1/status`. While recording is disabled, valid, authorized record reads
   return 503 and model observations are local only.

   If a runtime revision rollback is still needed, keep recording disabled and use only a
   revision verified to read both legacy and extended history and admission documents.
   If no such revision is verified, stay on the current runtime with recording disabled.
   Never restore an incompatible reader or delete or reset persisted state to downgrade.
   Drain the outgoing revision and repeat the checks above.
2. Preserve the container, index and TTL policy. Never destroy retained data to roll back.
   Remove the records grant only after all writers drain and only if no longer required.
3. For exceptional deletion obtain written approval and use temporary, narrowly scoped
   privileges; revoke them and verify absence through the runtime. For disaster recovery,
   restore to an isolated environment under the approved backup procedure. Before reconnecting,
   recheck residency, encryption, effective access, TTL, original expiry times and prior
   deletions. Do not expose expired or previously purged data. Repeat the synthetic checks.
