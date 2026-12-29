# Contract: speech for a test case

`POST /v1/evaluation/speech`, only for the workload identity of the console, only where the runtime has the speech
model. Otherwise it's 404, like any unknown path.

**Request**: `X-Speech-Permit`, a one-time permit with its own audience, bound to the digest of the body, and JSON:

| Field | Rule |
| --- | --- |
| `text` | 1 to 4,096 characters: one or more whole turns |
| `voice` | One of the ten voices in [research.md](../research.md) |
| `speed` | `slow`, `normal` or `fast` |
| `accent` | Optional, 1 to 200 characters |

Unknown fields are refused. The accent is description only: it reaches the model as data beside the text.

**Answer**: 200 with raw sound (`audio/pcm`, 24 kHz, mono, 16 bits), at most 30 MB, never cached. The spoken words
matched the text.

**Refusals**: JSON with a fixed code and no text, with the codes and statuses of the judge operation.

| Code | Status | Meaning | The console |
| --- | --- | --- | --- |
| `unusable_answer` | 502 | Other words were spoken, the model refused, or there was no sound | Tries once more, then the job fails |
| `capacity_unavailable` | 503 | A request already runs, or no conversation slot is free | Waits and asks again, without counting it as a try |
| `upstream_unavailable` | 503 | No answer in 180 seconds, or the model can't be reached | Asks again for 10 minutes, then the job fails |
| `invalid_request`, `unauthorized`, `invalid_permit`, `too_long` | 400, 401, 403, 413 | As for judging | The job fails as `refused` |

If other words were spoken, `error` also has `difference`, a code without text: `more_words`, `fewer_words`, `number`
(only numbers differ) or `other_words`. The console shows it. Asked for with the
[approval](https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171931872).

**Limits**: one request at a time in the runtime. Logs and metrics hold the codes and the duration only.

Compatibility: The path is new and nothing else changes, so either application can be deployed first. The console offers the actions only if the runtime's status names the speech model. With an older runtime that has the model but not the path, a job fails as `unavailable` and leaves nothing behind.
