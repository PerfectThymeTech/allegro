# Contract: text conversations without progress reports, and `tool.status`

Extends the text endpoint in `docs/conversation-endpoints.md`. No new path.

## Setting

```json
{"settings": {"turnTiming": true, "toolStatus": true}}
```

`toolStatus` is a boolean, `false` if missing. Another type or an unknown key is refused with
`settings_not_supported`, as today. Only a text connection sends the event. A voice connection accepts the
setting and sends nothing.

## Event, runtime to client

```text
event: tool.status
data: {"toolId": "order-lookup", "state": "started"}
```

| `state` | Sent when |
| --- | --- |
| `started` | An agent starts a tool |
| `ended` | The tool is done or has failed |

- `toolId` is the same one as in `turn.timing`. The event has no name, input or result of the tool, and it
  isn't logged.
- An `ended` never comes without a `started` with the same `toolId` before it.
- If the turn itself ends during a tool, no `ended` follows. The client takes the end of the turn as the end of
  the tool.
- A failure of the turn comes after `ended`, as an error like today.
- Several tools can run at the same time in the future. Today one runs after the other.

## Progress messages

The runtime sends no `progress` event in a text conversation any more. Voice keeps its own `progress`
events. Clients had to ignore unknown events and progress messages before, so none of them breaks.

## Advice for clients with callers

Show a neutral cue without names of agents or tools, for example moving dots. Start it when the message is
sent and end it at the first `text.delta`, at an error or at the end of the stream. `tool.status` and `agent.changed` can bring it back.

## Console relay

It passes the event to the browser only in a text test that asked for it, with exactly these two fields: an
identifier and one of the two values. Anything else ends the test with a protocol error, as with every
unknown event. Test Lab names agents and tools only for people who may see the names today.

Compatibility: optional and off by default, so a client that doesn't ask gets no new event and the same answers as before.

| Console | Runtime | Result |
| --- | --- | --- |
| old | new | answers without status lines, and nothing shows while waiting |
| new | old | text tests are refused with `settings_not_supported`, so the runtime is deployed first |
| new | new | the cue shows dots, handovers and tools |
