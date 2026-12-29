# Contract: recordings of simulated calls

Extends *Test recordings v1* in `docs/conversation-endpoints.md`. No new path.

## Claim in the start permit

```json
{"v": 1, "requested": true, "source": "quality_run", "runId": "<32 hexadecimal digits>", "ownerId": "<ID of the starter>"}
```

| Field | `test_lab` | `simulated_caller`, `quality_run` |
| --- | --- | --- |
| `runId` | forbidden | needed |
| `ownerId` | forbidden | needed, with the same rules as `actorId`. The tenant is always the permit's `tenantId` |

| Permit | Result |
| --- | --- |
| `origin` is `simulated_caller`, no `callerSha256`, `source` is one of the two | recorded for the owner, if a place is free |
| `callerSha256` together with a claim, also a malformed one | refused, `invalid_test_permit`, as today |
| `source` doesn't fit `origin` (`test_lab` with an origin, or one of the two without) | the call goes on, `"active": false` |
| Any other malformed claim | the call goes on, `"active": false` |

`ready` answers as today: `{"active": true, "id": "r_<runId>_<32 hexadecimal digits>"}` or
`{"active": false}`. `ownerId` is never logged and never in an answer.

## Status of the runtime

`voice.simulatedRecordingAvailable` is `true` while the runtime can record simulated calls, and missing
otherwise. `GET /management/status` of the console leaves it out, like `testRecordingAvailable`.

## `DELETE /v1/recordings/runs/{runId}`

New: after the owner check, `409` if the call or run with this ID goes on or ended less than 60 seconds ago.
This starts no deletion. Everything else stays as documented, also `409` for recordings that are still being
stored.

Compatibility: Test Lab's claim, `ready` and all paths are unchanged. No permit with the two sources was issued before, so none is without `ownerId`.

| Console | Runtime | Result |
| --- | --- | --- |
| new | old | the field is missing, so the choice isn't offered and no claim is sent |
| old | new, recording off | as today |
| old | new, recording on | the old console refuses the status because of the unknown field. So the console is updated first |
| new | new | the choice is offered while recording is on |
