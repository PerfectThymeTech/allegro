# Contract: `drop` on the caller's side

Extends *Speak as a simulated caller* in `docs/conversation-endpoints.md`
(`WS /v1/evaluation/caller-voice`, `caller.simulated.v1`). Everything else there stays.

## Console to runtime

```json
{"type": "drop", "sessionId": "<session>", "sequence": 12, "id": "turn-3"}
```

`id` is the ID of the last `turn` that the console sent. The words of this turn weren't
heard and won't be.

| When | Result |
| --- | --- |
| The turn is still being answered | its `turn` message follows as usual, without sound or transcript |
| The turn was answered | no answer; sound and transcript that are on their way can still arrive |
| The turn was `wait` or without words, or was dropped before | nothing happens |
| Another ID, or no turn yet | `invalid_control`, and the call ends |

The rules for `turn` stay: a second one is refused until the first is answered. After a
drop, the runtime sends no more sound or transcript of the dropped words, apart from what it
is sending at that moment. The answer to the next `turn` comes only when the voice has
finished them and the console has confirmed all sound that was sent. So sound and transcript
after that `turn` message belong to its words.

The console still confirms sound that it doesn't play with `audio.played`.

## Runtime to voice model

```json
{"type": "session.instructions.append", "delegation_id": null, "event_id": "<id>",
 "content": "Read the following exactly, without an introduction or explanation: <say> [text]</say>"}
```

One event for each part of the words, at most 500 bytes of content. The words contain no
`<` or `>`.

Compatibility: A new runtime works with the old console, which never sends `drop`. An old runtime refuses `drop` with `invalid_control`, so with a new console this simulated call fails. Only test calls are affected, and both apps come from one commit.
