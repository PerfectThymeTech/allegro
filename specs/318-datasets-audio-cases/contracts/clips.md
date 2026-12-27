# Clips

Two paths of the management application, for its own pages. Both need a session. Answers are
private and never cached, and errors have the form of the other `/v1` paths.

## `POST /v1/evaluation/clips`

For editors. The body is the WAV file. Needs the CSRF token of the session and the app's origin.

| Answer | When |
| --- | --- |
| 201 `{"id": "clip-…", "durationMs": 61000}` | Checked and stored |
| 401, 403 | No session; wrong origin or token, or not an editor |
| 408 `time_limit` | The upload took more than 4 minutes |
| 413 `too_large` | More than 30 MB |
| 422 `format` | Not WAV with 16-bit PCM, mono, 8, 16 or 24 kHz |
| 422 `too_long` | Longer than 10 minutes |
| 422 `damaged` | Empty or cut off, or its sizes don't match |
| 429 `busy` | Two uploads are already running |
| 503 `unavailable` | The setting is missing or has no address of the storage, or the storage doesn't answer |

## `GET /v1/evaluation/clips/{id}/audio`

For editors and testers. Answers with `audio/wav`.

| Answer | When |
| --- | --- |
| 200 | The whole clip |
| 206 | The asked range, one for each request |
| 401, 403 | No session; neither role |
| 404 | Unknown id |
| 416 | A range outside the clip |
| 429 | Four clips are already playing |
| 503 | As for the upload |

## Setting

| `CALLER_EVALUATION_STORAGE` | Effect |
| --- | --- |
| Missing | Evaluation is off, as today |
| `enabled` | Evaluation without audio clips, as today |
| `https://<account>.blob.core.windows.net`, with 3 to 24 lowercase letters and digits as account | Evaluation with audio clips |
| Anything else, also empty | The app doesn't start (`settings_invalid`), as today |

Compatibility: Both paths are new. `enabled` keeps its meaning and a missing setting keeps its
fingerprint. The optional `clip` of a case is described in [the data model](../data-model.md).
The import file of #145 doesn't change: a line with `clip` is refused like any unknown field.
