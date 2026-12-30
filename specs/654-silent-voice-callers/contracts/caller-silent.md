# Contract: a caller that stays silent

Extends *Speak as a simulated caller* in `docs/conversation-endpoints.md`
(`WS /v1/evaluation/caller-voice`, `caller.simulated.v1`). Everything else there stays.

## Runtime to voice model

```json
{"type": "session.commentary.append", "delegation_id": null, "event_id": "<id>",
 "content": "Read the following exactly, without an introduction or explanation: <say> [text]</say>"}
```

One event for each part of the words, at most 500 bytes of content. The second attempt has
the same event with only `[text]` as its content. The words contain no `<` or `>`.

## Runtime to console

After two silent turns in a row, the runtime sends its usual error and closes the
connection:

```json
{"type": "error", "code": "upstream_unavailable", "reason": "caller_silent"}
```

The other fields of the error are as for `caller_failed`. The console stores the reason
`caller_silent` with the failed call.

Compatibility: An old console takes the new reason for a broken conversation and stores `conversation_broke`, so a new runtime works with it. An old runtime never sends the reason, so a new console works with it and only waits up to 5 seconds longer for a silent goodbye. An old console can't read calls that a new one stored with the reason.
