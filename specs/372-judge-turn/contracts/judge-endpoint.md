# Contract: judge endpoint, a turn without a stored trace

Extends the [contract of #139](../../139-judge-scoring/contracts/judge-endpoint.md). Path, sign-in,
permit, limits, answers and refusals stay as they are.

## New optional field

`lastTurn`, for the kinds `model` and `tool_use`. It says that the conversation isn't stored and that
the question is about the last answer.

```json
{"lastTurn": {"steps": [
  {"kind": "tool", "agentId": "agent-1", "tool": "tool_0f3a", "failed": false},
  {"kind": "handover", "from": "agent-1", "to": "agent-2", "applied": true}
]}}
```

- `steps` has the fields of [Step](../data-model.md#step). It is required exactly when the judge reads
  the trace: for `tool_use`, and for `model` with `trace` in `reads`. Anything else is
  `invalid_request`.
- With `lastTurn` the runtime reads no stored conversation, whatever the permit names. The permit has
  the session ID of the test as `conversationId` and `evaluation-1` as `actorId`.
- All steps belong to the turn `turns`. A rule treats them like stored calls: a tool that isn't in
  `agents` for its agent fails, and so does a failed call if `failedCallsFail` is set.
- For `model` the runtime adds fixed sentences to its instructions: judge only the assistant's
  answers in the last turn; and with `trace`, that it covers only this turn and that what the tools
  returned is missing. With `pass_fail` it is to answer `unsure` if it can't decide without that; with
  `one_to_five` it is to score what it sees and to say in its sentence what it couldn't check.

Compatibility: the field is optional, and runs and **Try it** never send it, so their requests and
answers stay the same. An older runtime answers 400 `invalid_request`, which the page shows as an
error. The runtime is deployed first.
