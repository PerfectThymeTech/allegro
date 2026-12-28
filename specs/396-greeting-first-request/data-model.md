# Data model: A request during the greeting is answered

No stored data, message field or allowed value changes. The runtime keeps one
signal in memory for each session: does the greeting's request hold the place?
Only voice requests wait for it.

| Greeting | Place held | Caller's request |
| --- | --- | --- |
| Not started, or no attempt recorded | no | starts at once |
| Attempt recorded, request running | yes | waits |
| Skipped or late, request still running | yes | waits |
| Skipped while its attempt is being recorded | until the attempt is confirmed and settled | waits for that |
| Skipped before its request was sent | no, once settled | starts at once |
| Request ended with a clear result | no | starts at once |
| Request failed without a clear result | yes, until 60 seconds after its start | waits, and may run out of budget |

The signal only says when to try. `services/admission.py` still decides whether
the caller's request gets the place.
