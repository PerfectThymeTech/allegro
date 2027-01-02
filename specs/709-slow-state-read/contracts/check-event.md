# Contract: log entry `test.check`

Only the check once per second writes this entry: one for each disturbance, when a check succeeds
again or when the call ends. It has the common fields of the
[monitoring runbook](../../../docs/runbooks/monitoring.md), including the correlation ID of the call.

| Field | Value |
| --- | --- |
| `outcome` | `success` with `recovered`, `failure` with `ended` |
| `reason_code` | `recovered`: a check succeeded. `ended`: the call ended during the disturbance |
| `cause` | of the first bad check: `state_slow`, `state_refused` or `sign_in_unavailable` |
| `check_seconds` | from the start of the first bad check to the end of the disturbance |

- `state_slow`: no answer within the limit. `state_refused`: every other failed read, also a broken
  connection or an unreadable answer. `sign_in_unavailable`: the sign-in service gave no answer.
- `ended` doesn't say that the disturbance caused the end: a caller can also hang up during it.
  `test.slot` for the same call says `state_store` if the disturbance was the reason.
- There is no entry for a text conversation, for a start, or for a slow read that only the sound met.

Compatibility: The entry, the reason `ended` and the field `cause` are new. No existing entry, field or alert changes its form or meaning.
