# Research: A short silence before the handover is no gap

## Trial of the design

The results come from a scratch copy outside the repository, with the real conversation code and
controlled doubles for the voice service and the model. The caller says "The order number is
twelve.", which ends at 1 second, and the wait is set to 0.3 seconds. Nothing was measured in `int`.

| Gap before the handover | Before | With the planned fix |
| --- | --- | --- |
| 0.7 seconds | marked, waits 0.3 seconds | plain words, no wait |
| 1.5 seconds | marked, waits 0.3 seconds | plain words, no wait |
| 1.501 seconds | marked, waits 0.3 seconds | marked, waits 0.3 seconds |
| 2 seconds | marked, waits 0.3 seconds | marked, waits 0.3 seconds |
| No new words, 0.7 seconds after the last request | counted as missing words, waits 0.3 seconds | the same |

With the fix, the log named the gaps 0.7, 1.5, 1.501 and 2.0, and none in the last row.

In the five test files that cover voice requests and log events, 294 tests passed and 15 failed.
All 15 expect the mark or the wait with a gap below one second: 13 in
`test_voice_delegation_context.py` and 2 in `test_conversation.py`.

**Not covered**: the 15 tests with new times, the repository check and the rest of the backend
tests. The tasks and CI run them.

## Decisions

**D1: A constant, not a setting.** The issue names the value and asks for a field in the log to
check it. A setting would also need infrastructure, validation and documents.

**D2: A request without words keeps today's rule.** If the limit applied here, the last word of
the request before could make an empty request look complete. The runtime would then ask the
caller to repeat without waiting for the words.

**D3: The gap is the one at the end of the wait.** It is the value that decided about the mark,
so the log never contradicts itself. The length of the wait is already logged.

**D4: The regression gets a new test file.** Its evidence holds only while the file stays as it
was when it failed, and the fix changes the times in the existing files.

Rejected: removing the mark. Requests that really miss words need it (#556).

Rejected: telling the agents to ignore the mark. It would then say nothing in the cases where it
is right.
