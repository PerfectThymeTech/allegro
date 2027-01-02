# Contract: what others see when a model fails

Compatibility: Every change adds a value or an optional field. An environment without another model and a conversation without a failure send the same messages as today. Management and runtime are deployed together: an older management shows the new end of a text conversation as a fault, and refuses a service status with the new field, which the runtime therefore only sends if something happened.

## End of a voice call

For the platform that handed over the call, and for Test Lab:

```json
{"type": "ended", "code": "service_unavailable", "cleanupStatus": "pending"}
```

The connection then closes with the code 1000 and the reason `service_unavailable`.

- It can come before `ready`, if no voice model starts or no text model passes the check.
- It comes during a call if the voice connection breaks, or if both text models failed for two requests
  in a row.
- Nothing is said before it. The platform speaks to the caller and sends the call elsewhere.
- No other end has this code. Until now, a refused start gave an `error` with `upstream_unavailable`.
  Faults of the store, the sign-in and the configuration still give an `error`.

## End of a text conversation

After the second message in a row without an answer, the stream ends with this event:

```text
event: ended
data: {"code": "service_unavailable"}
```

The first message without an answer gives today's error, and the person can ask again.

## Permit of a test

`pretend` is an optional field of the signed permit. Values and rules: `StartPermit.pretend` in the
[data model](../data-model.md).

| Value | The test behaves as if |
| --- | --- |
| `voice_refused` | the voice model refuses both starts |
| `text_fails` | the main text model fails for every request |
| `text_slow` | the main text model has no first word within its limit |
| `models_broken` | the main voice and text models already count as broken |
| `nothing_works` | every model fails |

## Service status

`modelFailures` is only there if something happened in the last hour:

```json
{"modelFailures": {"models": [{"model": "gpt-main", "other": "gpt-fast",
  "since": "2027-01-02T12:00:00+00:00", "works": false}], "endedAt": null}}
```

`other` is null without another model. `endedAt` is the last end with `service_unavailable`, or null.

## Log

| Entry | Code | When |
| --- | --- | --- |
| `test.model.replaced` | `<model>_failed` or `<model>_avoided`, with `_pretended` at the end for a pretended failure | Another model took the place of this one |
| `test.model.broken` | the model | A model counts as broken |
| `test.alert` | `model_broken` or `service_unavailable` | The same, and each end for this reason; the alarm reads it |

`<model>` is `strong`, `fast`, `voice` or `other_voice`. No entry has words of the call or text of a
service.

## Configuration

`CALLER_LIVE_OTHER_DEPLOYMENT` and `CALLER_LIVE_OTHER_MODEL`: both or neither. They must differ from the
voice model in use. Without them, there is no third voice start.
