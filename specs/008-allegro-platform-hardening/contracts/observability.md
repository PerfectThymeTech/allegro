# Contract: Observability events

**Owner**: runtime `observability.py` (closed sets). Documented in `docs/runbooks/monitoring.md` in the same change.

| Operation | Outcome | Reasons | Fields | Measurement | Emitted when |
|-----------|---------|---------|--------|-------------|--------------|
| `test.slot` | success | `released` | `failure`, `unconfirmed` (bool), `by` (`close`, `sweep_fenced`, `sweep_owner`) | `slot_release_seconds`: from the failure to the release | A slot of a failed test was released (FR-029) |
| `test.session.end` | success / failure | `inactivity`, `time_limit`, `other` | `goodbye`, `cancelled_wait` (bool) | `goodbye_seconds`: from `begin_closing` to `ended` | A server-side end of a voice session finished; `failure` when the goodbye was not delivered |
| `test.wait` | success / failure | `answer`, `failed`, `cancelled`, `budget`, `closing` | `remarks` (0–10) | `wait_seconds`; `first_remark_seconds` when a remark was spoken | A voice wait with feedback ended; `failure` for `failed` and `budget` |
| `test.cleanup` | failure | **`unconfirmed`** (new reason) | `unconfirmed` (`live`, `model`, `live+model`) | — | A release used `released_unconfirmed` evidence (FR-016) |

**Closed sets**:

| Field | Values |
|-------|--------|
| `failure` | `live_start`, `live_connection`, `live_unconfirmed`, `model`, `state_store`, `browser`, `restart`, `cleanup`, `other` |
| `goodbye` | `delivered`, `fallback`, `not_delivered` |
| `sound` | `off` (not in use), `played`, `not_played` (the wait ended before the sound's start time) |

All events also carry the mode as `kind` (`text` or `voice`) and the reason as `reason_code`, like the existing events. None carries messages, transcripts, goodbye text, cue text, descriptions or configuration. `tests/unit/test_observability.py` asserts the closed sets and the absence of content.

## Alert: slot release above 30 s (SC-001)

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "slot_release_seconds"
| extend entry = parse_json(Log_s)
| where tostring(entry["measurement"]) == "slot_release_seconds"
| where todouble(entry["value"]) > 30
| summarize Count = count()
```

- **Threshold**: any occurrence in the monitoring module's 15-minute window, evaluated every 5 minutes (alert when `Count > 0`).
- **Owner**: the runtime on-call.
- **Runbook**: `docs/runbooks/monitoring.md#slow-slot-release`. It checks the `by` and `failure` fields, then the authority (`python -m caller_runtime.recovery`, preview).
- **Delivery**: through the existing action group, as a query alert in `code/infra/terraform/modules/monitoring/main.tf` (`local.query_alerts`), with the renamed `runbook_url` (R5).
- **Delivery evidence** (Constitution VII): the action group's delivery was shown for representative failures in earlier features. The query is run on int against the `test.slot` events of the failure acceptance runs. Both are cited in the acceptance record.

## Queries for the success criteria

**SC-001 / SC-002**: slot releases after failures.

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.slot"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "test.slot"
| summarize n = count(), max_seconds = max(todouble(entry["value"])) by failure = tostring(entry["failure"]), by_ = tostring(entry["by"])
```

**SC-003**: server-side ends and goodbyes.

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.session.end"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "test.session.end"
| summarize n = count() by reason = tostring(entry["reason_code"]), goodbye = tostring(entry["goodbye"])
```

**SC-004**: waits.

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.wait"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "test.wait"
| summarize n = count(), p90_first_remark = percentile(todouble(entry["first_remark_seconds"]), 90),
    remarks = avg(todouble(entry["remarks"])) by reason = tostring(entry["reason_code"])
```

The waiting sound is checked by listening on int (research R11), not by telemetry.
