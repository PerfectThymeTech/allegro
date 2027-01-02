# Data model: One slow read of the stored state doesn't end a running call

Nothing stored changes: no field, format, value or write. What is new lives only in the memory of
the runtime and is gone after a restart. Like every running call, it is lost with the process.

| In memory | For | Content | Ends |
| --- | --- | --- | --- |
| Last confirmed state | the runtime | the state of the read or own write that began last, and when it began; no read that overlapped an own write | replaced by the next one |
| Read during a write | the runtime | the state of a read that began while an own write was under way, and when it began | the next own write begins or ends |
| Repeat | each running call, at most one | start of the first bad check, cause of the last one | success, refusal, end of the call, or 5 seconds |
| Given up | each running call | the call had no successful check for 5 seconds | the slot is released |

## States of a running call

| State | Next |
| --- | --- |
| Confirmed | bad check: repeat begins |
| Repeat | check succeeds: confirmed, and the next disturbance has its own 5 seconds |
| Repeat | refusal, stop or time over: the call ends for that reason |
| Repeat | 5 seconds: given up |
| Given up | every later check fails with `authority_unavailable`, also if the store answers again; the call ends |
