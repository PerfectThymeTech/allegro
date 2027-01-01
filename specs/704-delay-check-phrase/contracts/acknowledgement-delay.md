# Contract: the wait before the automatic acknowledgement

## Request to the voice service

`session.start` gets one more field in the delegation:

```json
"delegation": { "type": "client", "acknowledgement_delay_ms": 800 }
```

OpenAI's [reference](https://developers.openai.com/api/reference/resources/live/primary-websocket)
allows 0 to 800, with 0 as the default. Microsoft's
[reference](https://learn.microsoft.com/en-us/azure/foundry/openai/gpt-live-reference) doesn't list
the field. An attempt without it sends exactly the request of today. The
[data model](../data-model.md) says which attempt has it.

## Log entry `test.live.acknowledgement_delay`

The runtime writes this entry for operators. It is one of the diagnostic events in the
[monitoring runbook](../../../docs/runbooks/monitoring.md#diagnostic-events) and has their
common fields.

| Field | Value |
| --- | --- |
| `severity` | `WARNING` |
| `outcome` | always `failure`: it is about the setting, not about the call |
| `error_code` | `refused` or `unconfirmed` |

- `refused`: the service refused an attempt because of the setting. The replica leaves it out from
  then on, so there is one entry per restart, or a few if calls started at the same time.
- `unconfirmed`: a session began, but the service left the setting out of its answer or confirmed
  another time. There is one entry for each such call.
- It never contains text from the service.
- `test.live.second_attempt` and `test.live.failure` are written as today, also next to `refused`.

Compatibility: The request gets one optional field, and a service that refuses it gets the request of today in the second attempt. The log entry is new, and no existing entry, field, alert or message changes its form. The version before the change works with the same service and the same stored data.
