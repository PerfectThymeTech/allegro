# Contract: `POST /v1/evaluation/listen`

Judges how the agent sounds in one call. Only the console calls it. Without a speech model in the
environment the path doesn't exist (404).

## Request

| Part | Value |
| --- | --- |
| `Authorization` | token of the console's identity |
| `X-Listen-Permit` | signed for the purpose `/listen` and this body, valid for at most 30 seconds, used once |
| `Content-Type` | `application/octet-stream` |
| `Content-Length` | required, at most 19,200,000 + 65,536 bytes |
| Body | one line of JSON with `rubric` (at most 8 KiB) and `turns` (0 to 50), a line feed, then the agent's sound: 16-bit little-endian, mono, 16,000 samples a second, at most 10 minutes |

Order of the checks: HTTPS, identity, permit (signature, purpose, time, first use), size, one request at a
time, a free conversation slot. Only then the body is read, within 20 seconds and never past the limit. At
the end its hash is compared with the permit.

## Response

`200` with `{"outcome": "score", "score": 1..5, "turn": <turns>, "reason": "<one sentence>", "model": "<deployment>"}`.

| Status | Code | When |
| --- | --- | --- |
| 400 | `invalid_request` | no size, no sound, or a wrong form |
| 401 | `unauthorized` | not the console |
| 403 | `invalid_permit` | missing, used, late, for another purpose or another body |
| 413 | `too_long` | over the limit |
| 502 | `unusable_answer` | the model answered late, not at all or in another form |
| 502 | `refused` | the model refused for good (401, 403, 404 or 413), so asking again can't help |
| 503 | `capacity_unavailable`, `upstream_unavailable` | busy or away |

The model is asked exactly once, for at most 120 seconds, with storing switched off. Beside the sound it gets one
fixed sentence, which says that the recording of the assistant follows. A refusal has only its
code. The event `evaluation.listen` has the code and the time.

Compatibility: this is a new path. The existing operations and their permits don't change. A console with this feature works with a runtime without it: the path is missing, so the judge ends in Error, or isn't part of the run when the status names no speech model.
