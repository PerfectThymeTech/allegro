# Conversation records

The runtime on-call supports the [record writer](../architecture.md#conversation-records) and
[management reads](../conversation-endpoints.md#conversation-record-reads). The configured
`alerts.owner` owns sustained drop incidents. Keep callers running even if recording fails.
These records are operational metadata, not an audit or a source for replay.

## The two values

Both are under `app_environment` in the environment file. Only `int` may set them, with made-up data; the
checks refuse either one in every other environment. Neither controls test voice audio.

| `data_store.records_storage_enabled` | `application.records_enabled` | Storage, access and alert | Runtime |
| --- | --- | --- | --- |
| missing or `false` | missing or `false` | none | doesn't record |
| `true` | missing or `false` | exist | doesn't record, and answers 503 for records |
| `true` | `true` | exist | records |
| missing or `false` | `true` | refused | refused |

`application.summaries_enabled` (`CALLER_SUMMARIES_ENABLED` in the runtime) is separate and off everywhere, also in
`int`. Set to `true`, the runtime asks the fast text model for a short summary after each conversation, stores it
with the record and returns it to the console. It needs `records_enabled`: Terraform and the
[environment check](terraform-delivery.md) refuse it without, and the runtime logs `summary_settings_invalid` and
keeps summaries off.

**The storage can't be taken back with a value.** Container, index, `textOrder`, the runtime's role with its
assignment and `alert-record-drops` are protected, so a plan that would delete them fails.

## Before real callers

These are due before other people or real callers use an environment with records, and stay open in
[#287](https://github.com/PerfectThymeTech/allegro/issues/287). Until then, use only made-up data.

- Another person reviews privacy and security.
- The latency comparison passes on the exact revision. On Windows and Linux: 25 matched pairs per platform, all
  five modes, caller parity and exact losses, reported dispersion and median paired p95 increases of at most
  3 ms/turn and 0.1 ms/frame in each mode
  ([amended 2026-12-21](../../specs/118-conversation-records/research.md#r9-turn-latency-budget-of-3-ms)).
  Then the same budgets with deployed managed services, two replicas and the SC-003 workload. Missing, failed,
  skipped or stale results don't count, and neither do test doubles in CI.

## Switch on

1. An independent review **agent** that had no part in the design reviews privacy and security, and the result is
   in [#287](https://github.com/PerfectThymeTech/allegro/issues/287) for the exact revision. An agent does this
   review, not a person. It comes before the first of the two values, because the storage already grants access.
2. Check that the runtime image is built from `193448c` or later (see [the oldest image](#roll-back-or-restore)).
3. Set both values to `true` and deploy. The plan adds the five objects of the storage and changes the runtime
   app. It deletes nothing; stop if it does. The runtime starts after the storage and its access exist.

   To look at the storage first, set only `records_storage_enabled`, deploy, and set `records_enabled` later.

**Summaries:** the independent privacy review of the summaries comes first and is recorded in
[#297](https://github.com/PerfectThymeTech/allegro/issues/297). Then set `summaries_enabled` to `true` and deploy.
Only conversations that end afterwards get one. In `int`, check about 20 made-up conversations for names and other
personal data and write the number of hits into #297. Other conversations go on meanwhile, and a hit switches
nothing off: the number decides what has to be better before real callers.

How long records stay, also under `app_environment.application`:

| Input | Runtime variable | Default and longest time |
| --- | --- | --- |
| `record_production_ttl` | `CALLER_RECORD_PRODUCTION_TTL_SECONDS` | `7776000` (90 days) |
| `record_test_ttl` | `CALLER_RECORD_TEST_TTL_SECONDS` | `2592000` (30 days) |

Both are whole seconds from 1 to the longest time and apply to later writes only. Terraform, the runtime and the
check after a deployment refuse a longer time. Keep both at 14 days or more: the
Overview compares the last 7 days with the 7 days before, and shorter ones would lower the earlier figures without
any sign.

## Check

1. The deployment ends with the [environment check](terraform-delivery.md). It fails if the runtime doesn't match
   the file. If the runtime logs `record_settings_invalid`, it doesn't record and uses the default times: correct
   the values.
2. Check that the `Conversation Records Runtime` assignment covers only the container `conversation-records` and
   only the runtime identity, and that no inherited grant adds more. Never add a key, a grant for the
   management app or a public endpoint.
3. Hold a text and a voice conversation in Test Lab with made-up data. Both appear under Conversations and in the
   numbers of the Overview, each closed conversation once. A new role assignment can take some minutes to work:
   until then records can answer 503 or be dropped.

## Switch off

Set `records_enabled` to `false`, leave `records_storage_enabled` at `true`, and deploy. The plan changes only the
runtime app. Calls and chats go on, Conversations and the Overview say that conversations aren't set up here, and
record reads answer 503 `records_off`. The code `records_unavailable` means instead that the records are on but can't
be read.

- **Kept:** all stored records, until they expire. They expire on time while recording is off too.
- **Missing for good:** conversations held while recording is off. Never backfill them from the history.
- **Can be lost:** the last writes of conversations that are open during the switch. The outgoing runtime gets a
  short time to finish them.

To switch on again, set `records_enabled` to `true` and deploy. Records that haven't expired are back.

**To switch off only the summaries,** set `summaries_enabled` to `false` and deploy. The runtime then asks for none,
stores none and returns none, so the stored ones are hidden too. They stay in their records until these expire, and
switching on again shows them again. If one has to go, for example because of a name in it,
[remove it](#roll-back-or-restore) first.

## Roll back or restore

1. **To stop recording,** [switch off](#switch-off). Never take `records_storage_enabled` back for that: Terraform
   refuses with "Instance cannot be destroyed". Don't remove the protection, edit the state, target around the
   failure or delete retained data, access, the procedure or the alert to make a plan pass.
2. **To go back to an older runtime image,** switch off first and let open conversations end. Check calls, chats
   and `/v1/status`. The oldest image to go back to is the first one with summaries (#736): older ones refuse the
   optional field `summary` in stored records and answer 503. Those before #121 do so for the link between a call
   and its text, those before #606 for the voice of a call, and those before `193448c` (#410) for the waiting
   times. An older image works again once all records with such a field have expired. Never delete history or
   reset admission to go back further. Stay on the current image with recording off instead.
3. **For exceptional deletion** obtain written approval and use temporary, narrowly scoped
   privileges; revoke them and verify absence through the runtime.
4. **For disaster recovery** restore to an isolated environment under the approved backup procedure. Before
   reconnecting, recheck residency, encryption, effective access, TTL, original expiry times and prior
   deletions. Do not expose expired or previously purged data. Repeat the [checks](#check).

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
- **"No summary":** this is normal if the person said nothing, the conversation went on, or `summaries_enabled` is
  off. Otherwise count `conversation_record.summary` with `failed` in the
  [log](monitoring.md#diagnostic-events). The entry has no cause. Check in this order: a quality run that kept
  both places of the judges busy, errors or limits of the fast text deployment, `conversation_record.write`
  failures, and a restart, which leaves no entry. An answer that didn't pass the check also counts as `failed`.
  With more than 256 conversations waiting on a replica, further ones get no summary and no entry. A summary is
  never written later.
- **Stale status:** compare real provider completions with the one-minute write interval per
  model per replica. A restart may lose unflushed observations. A failing store read falls
  back to local state independently per model. Reachability alone does not verify persistence.
