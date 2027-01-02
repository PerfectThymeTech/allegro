# Data model: A tool that fails doesn't end the conversation

No stored field or format changes. An existing field gets one new kind of value:

| Value | Where | Before | Now |
| --- | --- | --- | --- |
| Reference of a closed tool attempt | the slot of the session | `completed-<id>` or `denied-<id>` | also `no-answer-<id>` for a failed or interrupted call of a tool that only reads |

These values exist only while the runtime works:

| Value | Lives as long as | Meaning |
| --- | --- | --- |
| Seconds used by tools | one answer | the sum over all calls, at most 15 |
| Failed calls | one answer | how often a call with the same tool, action and inputs has failed |
| Attempt being closed | one session | the last failed attempt of a tool that only reads, until it is closed |

States of a tool attempt:

| From | Event | To |
| --- | --- | --- |
| open | a result or a refusal arrives | closed, as today |
| open | a call of a tool that only reads fails or is interrupted | closed as no answer |
| open | a call of any other tool fails or is interrupted | stays open until the session ends, and every later call is refused |
