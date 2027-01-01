# Contract: log entry `test.live.second_attempt`

The runtime writes this entry for operators, once for each voice start whose second attempt was
recorded and could be sent. It is one of the diagnostic events in the
[monitoring runbook](../../../docs/runbooks/monitoring.md#diagnostic-events) and has their
common fields.

| Field | Value |
| --- | --- |
| `severity` | `WARNING` |
| `outcome` | `success` if the session began, otherwise `failure`, also for a start that was cancelled |
| `error_class` | the class of the first failure |
| `error_code` | the fixed code of the first failure, with the same values as for a start in `test.live.failure` |

- It never contains text from the service, instructions or an address.
- It is the only record that the end of the first attempt wasn't confirmed.
- With `success` there is no `test.live.failure` for this start, and the end of the call is
  logged as usual.
- With `failure`, `test.live.failure` names the second failure, unless the start was cancelled
  or the runtime refused it, for example because the call ended. That is as today.
- Without a second attempt there is no such entry. That also holds for one that was stored but
  never sent, because the call ended or the start was cancelled at that moment.

Compatibility: The entry is new, and no existing entry, field, alert or message changes its form. Until now every diagnostic event had the outcome failure; this is the first that can have success, so a search for diagnostic events by outcome doesn't find the starts that worked.
