# Contract: what others see when a model fails

Compatibility: Every change adds a value or an event. An environment without another model and a conversation without a failure send the same messages as today. Management and runtime are deployed together: an older management shows the new end of a text conversation as a fault.

## End of a voice call

For the platform that handed over the call, and for Test Lab:

```json
{"type": "ended", "code": "service_unavailable", "cleanupStatus": "complete"}
```

`cleanupStatus` is `complete` if the place of the call is free again, otherwise `pending`, as for every
other end. The connection then closes with the code 1000 and the reason `service_unavailable`.

- It can come before `ready`, if no voice model starts or no text model passes the check.
- It comes during a call if the voice connection breaks, or if both text models failed for two requests
  in a row.
- If a running call ends because of the text models, the voice first says one fixed sentence in the
  language of the call: "I'm sorry, I can't help right now. Please try again later." If the voice doesn't
  manage that within the limits of a goodbye, the call ends without it.
- Before any other end for this reason, nothing is said. In every case, the platform can speak to the
  caller and send the call elsewhere.
- No other end has this code. Until now, a refused start gave an `error` with `upstream_unavailable`.
  Faults of the store, the sign-in and the configuration still give an `error`.

## End of a text conversation

After the second message in a row without an answer, the stream ends with this event:

```text
event: ended
data: {"code": "service_unavailable"}
```

The first message without an answer gives today's error, and the person can ask again.

The history stays. As after any other end except a goodbye, a later message with the same
`conversationId` goes on with the conversation, and its record is open again. So nobody has to start
over once the models work again.

## Log

| Entry | Code | When |
| --- | --- | --- |
| `test.model.replaced` | `<model>_failed` or `<model>_avoided` | Another model took the place of this one |
| `test.model.broken` | the model | A model counts as broken |
| `test.alert` | `model_broken` or `service_unavailable` | The same, and each end for this reason; the alarm reads it |

`<model>` is `strong`, `fast`, `voice` or `other_voice`. No entry has words of the call or text of a
service.

## Configuration

`CALLER_LIVE_OTHER_DEPLOYMENT` and `CALLER_LIVE_OTHER_MODEL`: both or neither. They must differ from the
voice model in use. Without them, there is no third voice start.
