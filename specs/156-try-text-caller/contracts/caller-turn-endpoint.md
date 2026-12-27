# Contract: caller-turn endpoint and its permit

`POST /v1/evaluation/caller-turn` on the runtime, HTTPS only, JSON, at most 1 MiB. Only the management
app calls it. It writes the next message of a simulated caller and stores nothing.

## Protection, in this order

The same code as for `POST /v1/evaluation/judge` (see its
[contract](../../139-judge-scoring/contracts/judge-endpoint.md)):

1. Sign-in of the management app.
2. The permit in the header `X-Caller-Permit`: same key, algorithm, claims, 30 seconds, one use and
   hash of the body as the permit for judges. Its audience is the one of the start permit followed by
   `/caller`, so none of the three kinds of permit works for another path.
3. The conversation has to exist for the technical caller in the permit. That it is a running try is
   checked by the management app, which signs a permit only for one.

## Request

| Field | Value |
| --- | --- |
| `instructions` | the caller's instructions, 1 to 4,096 bytes |
| `mood`, `language` | from the caller, 1 to 200 characters each |
| `transcript` | messages in order, each with `speaker` (`agent` or `caller`) and `text`. The first and the last are from an agent, at most 50 are from the caller |

Unknown fields are refused. Success criteria and limits aren't part of the request.

## Answer 200

```json
{"message": "…", "next": "go_on", "model": "…"}
```

| `next` | `message` |
| --- | --- |
| `go_on` | 1 to 1,000 characters, not only spaces |
| `goal_reached`, `gave_up` | 0 to 1,000 characters |

## Refusals

The runtime's usual form, for example `{"error": {"code": "unusable_answer"}}`:

| Status | Code | Meaning | What the try does |
| --- | --- | --- | --- |
| 400 | `invalid_request` | Format | Error |
| 401 | `unauthorized` | No valid sign-in | Error |
| 403 | `invalid_permit` | Permit missing, expired, used, for another body or of another kind | Error |
| 409 | `trace_gone` | The conversation doesn't exist | Error |
| 413 | `too_long` | Over 1 MiB, or over the model's input limit | Error |
| 502 | `unusable_answer` | The answer isn't in the format, the model refused, or it took over 30 seconds | Error |
| 503 | `capacity_unavailable` | Two requests run already, no conversation slot is free, or the model answered 429 | Waits within the caller's minutes |
| 503 | `upstream_unavailable` | Storage or model can't be reached | Waits within the caller's minutes |

Every answer has `Cache-Control: no-store`. The log line has the code and the duration, and no text.

## Start permit

`origin` also allows `simulated_caller`, only for text and without the fields of recordings, like
`quality_run`. It marks the conversation record and gives no rights.

Compatibility: the path is new, and no existing request, answer or permit changes. An older runtime refuses the new origin, so a try can't start there. The runtime is deployed first.
