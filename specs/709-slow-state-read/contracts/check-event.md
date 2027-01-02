# Contract: log entry `test.check`

The runtime writes this entry for operators, once for each disturbance of a running call, when the
disturbance ends, also if the call ends at the same moment. It has the common fields of the
[monitoring runbook](../../../docs/runbooks/monitoring.md), including the correlation ID that the
other entries of this call have.

| Field | Value |
| --- | --- |
| `severity` | `INFO` with `success`, `ERROR` with `failure` |
| `outcome` | `failure` if the call ended because no check succeeded, otherwise `success` |
| `reason_code` | `recovered`: a check succeeded. `stopped`: the call ended for another reason. `unavailable`: no check succeeded for 5 seconds |
| `cause` | of the last bad check: `state_slow`, `state_refused` or `sign_in_unavailable` |
| `check_seconds` | time from the start of the first bad check to the end of the disturbance |

- `state_slow`: the store gave no answer within the limit. `state_refused`: every other failed
  read, also a broken connection or an unreadable answer. `sign_in_unavailable`: the identity
  couldn't be checked, because the sign-in service gave no answer.
- It never contains text from the store, the sign-in service or the conversation.
- With `unavailable`, the entry `test.slot` for the same call still says `state_store`.
- There is no entry for a check that succeeds within its limit, or for a call that hasn't begun.

Compatibility: The entry and the field `cause` are new. No existing entry, field or alert changes its form or meaning.
