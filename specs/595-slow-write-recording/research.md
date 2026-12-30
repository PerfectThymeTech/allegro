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

**D5: Fixed pause of 1 second.** One recording is one writer with at most about ten attempts,
so a growing pause has no use.

**D6: One log line for each survived fault.** It appears when the storage works again.

Rejected: a field in `recording.finished`. It can't give the duration and reason of several
faults, and it is missing if the recording fails later.
