# Contract: turn timing

Compatibility: additive and off unless asked for; clients that don't ask see no change, and an older runtime refuses the new setting, so the runtime is deployed first.

## Asking

Optional, on both endpoints. Any other key, or a value that isn't a boolean,
is refused with `settings_not_supported` as today.

```json
{"settings": {"turnTiming": true}}
```

- Voice: in the `authenticate` message, for the whole test.
- Text: in each request.

| Console | Runtime | Result |
| --- | --- | --- |
| v2 off | Old or new | Same messages as today |
| v2 on | New | One event per answered or interrupted turn |
| v2 on | Old | Refused with `settings_not_supported`; the test doesn't start |

## Event

`type` is `turn.timing`. All content is in `timing`. Voice adds the usual
`sessionId`, `sequence` and current `generation`. Text sends it as a
server-sent event. Every key below is always present.

```json
{
  "type": "turn.timing",
  "timing": {
    "mode": "speech",
    "messageId": null,
    "delegated": true,
    "interrupted": false,
    "estimated": false,
    "truncated": false,
    "totalMs": 2350,
    "phases": [
      {"kind": "end_of_turn", "id": null, "startMs": 0, "durationMs": 700, "ok": null},
      {"kind": "agents", "id": null, "startMs": 700, "durationMs": 1300, "ok": null},
      {"kind": "agent", "id": "billing", "startMs": 720, "durationMs": 1270, "ok": null},
      {"kind": "tool", "id": "invoice-lookup", "startMs": 1000, "durationMs": 400, "ok": true},
      {"kind": "speech_starts", "id": null, "startMs": 2000, "durationMs": 350, "ok": null}
    ],
    "handovers": [],
    "limits": {"usedMs": 1300, "allowedMs": 30000, "usedSteps": 2, "allowedSteps": 8}
  }
}
```

| Key | Rule |
| --- | --- |
| `mode` | `text` or `speech` |
| `messageId` | The id of the reply for text, null for voice |
| `totalMs` | Text: request to `text.completed`. Voice: caller stops to first audio. Null if interrupted. |
| `phases[].kind` | `received`, `delegated`, `agent`, `tool`, `reply`, `end_of_turn`, `agents`, `speech_starts` |
| `phases[].id` | Agent or tool id for `agent` and `tool`, otherwise null. The agents in order are the `agent` entries in order. |
| `phases[].ok` | For `tool` only: whether the call completed. Otherwise null. |
| `handovers[]` | `from`, `to` and `result`: `applied`, `refused_graph`, `refused_stale`, `refused_budget` or `refused_step_limit` |
| Times | Whole milliseconds from 0 to 3600000, counted from the start of the turn. Never negative: a wait that would be is 0 and `estimated` is true. |
| `limits` | The limits in force for this turn. Used values are 0 for an undelegated turn. |

**When it is sent:**

- Text: after the last `text.delta`, directly before `text.completed`.
- Delegated voice: with the first audio of the answer, or on interruption.
- Undelegated voice: before the `transcript.delta` of the caller's next words
  (not of late words from the same sentence), before the goodbye, or after
  `stop` and before `ended`.

## Log entry of the runtime

`test.turn`, once per turn, whether or not the client asked.

| Field | Values |
| --- | --- |
| Outcome | `success` or `failure` |
| Mode | `text` or `speech` |
| Reason | `completed`, `interrupted` or `failed` |
| `measurement` | Always `turn_seconds` |
| `value` | The total in seconds, or the time so far |
| `delegated`, `estimated` | Yes or no |
| `start_seconds` | Text: `received` + `delegated`. Voice: `end_of_turn`. |
| `agents_seconds` | All agents together |
| `answer_seconds` | Text: `reply`. Voice: `speech_starts`. |

Seconds are limited to 600. A phase that didn't happen is 0. No ids of agents
or tools and no content are logged.

## Console

- Asks only while Console v2 is on.
- Accepts exactly the keys and rules above, up to 32 phases and 4096 bytes.
- Passes a valid event on unchanged. The browser accepts it and shows nothing
  until #141.
- Drops an invalid event, logs `test.turn_timing.dropped` with the mode only,
  and continues. A dropped voice event still uses up its `sequence`.
- A message over the existing 8 KiB transport limit, or one that isn't valid
  JSON, still ends the test as today.
