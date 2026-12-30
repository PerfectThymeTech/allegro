# Contract: `request.status`

Extends the voice endpoint in `docs/conversation-endpoints.md`. No new path.

## Setting

```json
{"settings": {"turnTiming": true, "requestStatus": true}}
```

`requestStatus` is a boolean, `false` if missing. Another type or an unknown key is refused with
`settings_not_supported`, as today. Only a voice connection sends the event. A text connection accepts
the setting and sends nothing.

## Event, runtime to client

```json
{"type": "request.status", "sessionId": "…", "sequence": 12, "generation": 1, "state": "started"}
```

| `state` | Sent when |
| --- | --- |
| `started` | A request of the caller was accepted. A repeated message for the same request sends nothing |
| `ended` | No request is open any more: answered, failed or dropped |

- A second request while one is open sends another `started`. One `ended` follows when all are done.
- A request that is already over when its `started` would be sent gets none. This is possible only for a
  request that was accepted while an earlier one was ending.
- An `ended` can arrive before the answer is heard.
- An `ended` never comes without a `started` before it.
- `ended` is certain only while the call goes on. After the call has ended, none follows. The client takes the end of the call as the end of the
  request.
- The event has no words of the call, no names and no ID of the request, and it isn't logged.

## Console relay

It passes the event to the browser only in a voice test that asked for it, with exactly these fields and
one of the two values. Anything else ends the test with a protocol error, as with every unknown event.

Compatibility: optional and off by default, so existing clients see no difference.

| Console | Runtime | Result |
| --- | --- | --- |
| old | new | as today |
| new | old | voice tests are refused with `settings_not_supported`, so the runtime is deployed first |
| new | new | the status shows "Checking" |
