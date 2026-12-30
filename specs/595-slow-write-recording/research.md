# Research: One slow write no longer ends a recording

The trials ran in scratch scripts outside the repository, with `azure-storage-blob` 12.31.1,
`azure-core` 1.41.0 and a local HTTP server that acts as the storage. Nothing was measured
against Azure.

## What the storage client reports

| Case | Result |
| --- | --- |
| Append at an old position | `HttpResponseError`, 412, `AppendPositionConditionNotMet`; not `ResourceModifiedError` |
| Create of an existing recording | `ResourceExistsError`, 409, `BlobAlreadyExists` |
| No answer | `TimeoutError` after 2 seconds |
| Refused connection | `ServiceRequestError` |
| 401; 404 | `ClientAuthenticationError`; `ResourceNotFoundError` |
| 403, 408, 429, 500, 503 | `HttpResponseError` with the status |
| Connection lost on a reused connection | the HTTP client sends the request a second time, despite `retry_total=0` |
| Two appends that arrived without an answer, then repeated with their old position | 12 of 12 bytes stored, none twice |

## Catching up after a fault

32 seconds of both directions are 3,200 frames and 3,072,000 bytes for each recording. The
trial compressed synthetic noise with half a CPU, the default of a replica.

| Case | Time to catch up | Longest pause of the event loop |
| --- | --- | --- |
| Five recordings after a fault of 32 seconds | 3.6 to 3.7 s | 79 to 101 ms |
| One recording after a fault of 32 seconds | 0.4 to 0.5 s | up to 24 ms |
| Five recordings without a fault, windows ending together | – | 83 to 85 ms |

Pauses of 0.1, 0.25 and 0.5 seconds between the windows didn't shorten the longest pause.

## The planned change in a trial

The planned loop and queue ran in a copy of the backend, through the real recording code and a
synthetic append blob that checks positions. The times of the store were shortened, except in
the last row.

| Case | Code of today | Planned change |
| --- | --- | --- |
| An append without an answer that didn't arrive | `recording.failed` | complete, each part once |
| An append answered with 503 | `recording.failed` | complete, each part once |
| An append that arrived without an answer | `recording.failed` | complete, each part once |
| A create that arrived without an answer | `recording.failed` | complete, each part once |
| Two faults with a successful write between them | `recording.failed` | complete, each part once |
| A lasting fault, without an answer or with 503 | `recording.failed` at the first one | `recording.failed` at the end of the allowed time, with the storage as reason |
| The call ends and the fault lasts | not tried | `recording.failed` 13 seconds after the call, with the storage as reason |

The last row shows the trial. Since the review of the code, such a write may use all of the
15 seconds after the call.

Of the existing recording tests, 24 passed and 4 failed. The four expect the old limits of the
queue or that one failed attempt ends the recording; T002 adapts them.

## Decisions

**D1: Repeat in our own function.** It serves creating and appending, and it can tell
"already arrived" from a real failure.

Rejected: the retry of the Azure SDK. It treats the 412 of a write that did arrive as an
error, and its time isn't bounded by one deadline.

**D2: Trust the condition, not a read.** The position is enough to tell whether a write
arrived.

Rejected: reading the length of the recording first. The runtime may only add to recordings,
and a read right would be a new permission.

**D3: Make the existing queue larger.** It already keeps the order and the time of the sound.

Rejected: compressing while a write is repeated. It saves memory but needs a second queue and
a second task for at most 15 MiB.

**D4: Don't slow down the catching up.** The trial shows no gain.

**D5: Fixed pause of 1 second.** One recording has one writer, and one fault has about 10
attempts if they time out and about 30 if they fail at once. A growing pause has no use.

**D6: One log line for each survived fault.** It appears when the storage works again.

Rejected: a field in `recording.finished`. It can't give the duration and reason of several
faults, and it is missing if the recording fails later.
