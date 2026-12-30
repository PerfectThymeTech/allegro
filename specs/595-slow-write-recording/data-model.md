# Data model: One slow write no longer ends a recording

The stored recording keeps its format, metadata, path and expiry. Only the memory of the
runtime and the log change.

## One write

| State | Next | Result |
| --- | --- | --- |
| First attempt | accepted, or an append that already arrived | written, position moves on, no log line |
| First attempt | a fault that can pass | the fault starts, wait 1 second, repeat |
| First attempt | any other error | the recording ends as incomplete at once |
| Repeating | accepted, or already arrived | written once, position moves on, `recording.recovered` |
| Repeating | 30 seconds after the first failed attempt | the recording ends as incomplete |
| Repeating | the time after the call is over | the recording ends as incomplete, with the storage as reason |

## Limits

| Value | Before | Now |
| --- | --- | --- |
| One attempt | 2 s | 2 s |
| One fault | – | 30 s from the first failed attempt |
| Waiting sound of one recording | 512 frames, 256 KiB | 6,144 frames, 3 MiB |
| Waiting sound of a replica (five recordings) | 1.25 MiB | 15 MiB, about 19 MiB with its objects |
| Time after the call | 15 s | 15 s |
| Cut before the closing block | 13 s after the call | 13 s if a closing block could be written, otherwise 15 s |

## Log event `recording.recovered`

| Field | Value |
| --- | --- |
| outcome | `success` |
| reason | `storage_timeout` or `storage_unavailable` |
| `recording_ref` | hash of the recording ID, as in the other events |
| `duration_ms` | from the first failed attempt until the storage accepted the write |
