# Contract: judge endpoint and its permit

`POST /v1/evaluation/judge` on the runtime, HTTPS only, JSON, at most 1 MiB. Only the management app
calls it.

## Protection, in this order

1. Sign-in of the management app, as for the conversation records.
2. The permit in the header `X-Judge-Permit`, signed with the key of the start permits (RS256):

| Claim | Value |
| --- | --- |
| `iss` | as in the start permit |
| `aud` | the audience of the start permit followed by `/judge` |
| `iat`, `exp` | at most 30 seconds apart |
| `jti` | 32 random bytes; each can be used once |
| `tenantId`, `actorId` | the tenant, and `evaluation-1`, `evaluation-2` or `evaluation-3` |
| `conversationId` | the conversation that may be read |
| `bodySha256` | hash of the exact request body |

Unknown or missing claims, another algorithm or another caller are refused. A start permit is refused
here, and this permit is refused by the text and voice endpoints.

## Request

| Field | Value |
| --- | --- |
| `kind` | `model`, `correct_handover` or `tool_use` |
| `scale`, `rubric`, `reads` | only `model`: `pass_fail` or `one_to_five`, the instructions, and `transcript`, `trace`, `case` |
| `transcript` | turns in order: text of the caller, missing in turn 0, and the assistant's answers. Only if it is read |
| `case` | scenario, expected outcome and expected agent. Only if it is read |
| `turns` | number of the last turn |
| `agents` | ID, name and tools of each agent: hashed name and display name. Needed for `tool_use` and for `trace` |
| `expectedAgentId`, `maxHandovers` | only `correct_handover`. The ID is `null` when the tested revision has no such agent |
| `failedCallsFail` | only `tool_use` |

Unknown fields are refused. The runtime adds the trace itself.

## Answer 200

```json
{"outcome": "fail", "score": null, "turn": 3, "reason": "…", "model": "…"}
```

`outcome` is `pass`, `fail`, `unsure` or `score`. `model` is `null` for a rule.

## Refusals

The body has the runtime's usual form and nothing else, for example `{"error": {"code": "trace_gone"}}`:

| Status | Code | Meaning |
| --- | --- | --- |
| 400 | `invalid_request` | Format, or a transcript that doesn't match `turns` |
| 401 | `unauthorized` | No valid sign-in |
| 403 | `invalid_permit` | Permit missing, expired, used, for another body or of another kind |
| 413 | `too_long` | Over 1 MiB, or over the model's input limit |
| 409 | `trace_gone`, `trace_shortened` | The conversation has expired, or its older entries were shortened away |
| 502 | `unusable_answer` | The model's answer isn't in the format, or it took over 30 seconds |
| 503 | `capacity_unavailable` | Two requests run already, no conversation slot is free, or the model answered 429 |
| 503 | `upstream_unavailable` | Storage or model can't be reached |

Every answer has `Cache-Control: no-store`. The log line has the kind, the code and the duration.

Compatibility: the path is new, and no existing request, answer or permit changes. An older runtime answers 404, which the management app treats as `upstream_unavailable`. The runtime is deployed first.
