# Conversation records

The runtime on-call supports the [record writer](../architecture.md#conversation-records) and
[management reads](../conversation-endpoints.md#conversation-record-reads). The configured
`alerts.owner` owns sustained drop incidents. Keep callers running even if recording fails.
These records are operational metadata, not an audit or a source for replay.

## Inactive increment: hold before deployment

Conversation **metadata** defaults off. All reviewed environments, including `int`, must
stay off. This is independent of `CALLER_TEST_RECORDING_ENABLED` (test voice audio).
An absent switch is off. A malformed switch or invalid record TTL rejects the metadata
configuration as a unit, emits only `record_settings_invalid` for that setting error, and
keeps callers on the disabled path with the default record TTLs. Errors in required
runtime settings still refuse startup. Check the deployed values against the reviewed
inputs; a fallback is not an acceptable deployment.

With metadata off, a fresh plan has no records container or composite index, `textOrder`
procedure, records role or assignment, or `alert-record-drops`. No record writer, projection,
record-specific telemetry or durable model summary runs. Ordinary admission and text saves
continue; prior order markers survive. Before merge the maintainer must reconcile each
environment's actual resources, access, cost and running configuration with reviewed inputs
through an authorized process. Offline mocks do not establish deployed state. Stop on drift,
unknown ownership, any new effect or a destructive plan.

**Do not enable this increment.** T065 and all existing checks remain mandatory until
[the separate enforcement work](https://github.com/PerfectThymeTech/allegro/issues/287)
is in place. Require current evidence on the exact revision for Windows and Linux:
25 matched pairs per platform, all five modes, caller parity and exact losses, reported
dispersion and median paired p95 increases at most 3 ms/turn and 0.1 ms/frame in each mode
([amended 2026-12-21](../../specs/118-conversation-records/research.md#r9-turn-latency-budget-of-3-ms)).
Missing, failed, skipped or stale results do not qualify. Before first activation, also meet
both budgets with production-representative evidence (deployed managed services, two replicas,
the SC-003 workload); CI test doubles cannot provide it. Complete independent domain reviews
before any affected live operation or activation, whichever comes first. Require separate
authorization for each operation, trial and target environment/audience.

## Deploy and enable

These are prerequisites for a future authorized deployment, not an instruction to apply.
The current configuration selects the runtime and its dependencies together. Do not use a
single enable plan to bypass provisioning, readiness or rollback prerequisites. The trusted
deployment path must first support staging dependencies and disabling the runtime without
changing managed resources.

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
   Check any shorter retention requirement against existing items before rollout. Keep both
   lifetimes at 14 days or more: the console's Overview compares the last 7 days with the 7
   days before, and shorter ones would lower the earlier figures without any sign.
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

**Existing installations:** Terraform maps the former resource addresses to individually
protected instances. Switching the reviewed input off when these objects are managed
would remove them, so `prevent_destroy` blocks that plan. This is a stop, **not** a
successful runtime rollback. Keep the existing resources, grants, procedure, alert and
retention untouched. Do not remove protection, edit state, target around the failure or
enable metadata to make a plan pass. Escalate to the infrastructure owner for a separately
reviewed, non-destructive runtime-only disable path. If the state cannot be reconciled,
do not proceed.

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
2. Preserve the container, index, grant, projection, alert and TTL policy. Never destroy
   retained data or revoke access as part of the rollback.
3. For exceptional deletion obtain written approval and use temporary, narrowly scoped
   privileges; revoke them and verify absence through the runtime. For disaster recovery,
   restore to an isolated environment under the approved backup procedure. Before reconnecting,
   recheck residency, encryption, effective access, TTL, original expiry times and prior
   deletions. Do not expose expired or previously purged data. Repeat the synthetic checks.
