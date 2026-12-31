# Contract: an answer of the caller's model that can't be used

Extends *Speak as a simulated caller* (`WS /v1/evaluation/caller-voice`,
`caller.simulated.v1`) and *Write the next message of a simulated caller* in
`docs/conversation-endpoints.md`. Everything else there stays.

## Calls

`go_on` without words that can be spoken reaches the console as an ordinary `turn` with
`next: "wait"`, as when the caller chose to wait.

If two answers for one turn can't be used, or the conversation is too long, the runtime
sends the same error as today and closes the connection:

```json
{"type": "error", "code": "upstream_unavailable", "reason": "caller_failed"}
```

The code of the refusal is only in the log, as `refusal` of `evaluation.caller_voice`.

## Text conversations

The response and its codes stay. `unusable_answer` now means that two answers in a row
couldn't be used, or that the time was over. If no conversation slot is free before the second request, the
response is `capacity_unavailable`.

Compatibility: No message, field or code between console and runtime is new, so any console works with any runtime. The log event has one more optional field, and existing queries keep working.
