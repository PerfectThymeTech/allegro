# Data model: A simulated caller that says nothing for a moment stays in the call

Nothing stored is new or changed. One field of a log event is new.

## An answer of the caller's model in a call

| First answer | Second request | Result |
| --- | --- | --- |
| words, or an ending | none | as today |
| `go_on` without words that can be spoken | none | `wait` |
| `unusable_answer` | at once | the result of the second answer |
| `capacity_unavailable`, `upstream_unavailable` | after one second | the result of the second answer |
| `too_long` | none | the call ends |
| no answer within 30 seconds | none | the call ends with `unusable_answer` |

A second answer that is refused ends the call with its own code. In a text conversation,
`go_on` without words is `unusable_answer`, and only `unusable_answer` has a second request.

## The log event `evaluation.caller_voice`

| Field | Value |
| --- | --- |
| `reason_code` | as today; `failed` when the caller's model ended the call |
| `turns` | as today: the number of turns, not of requests |
| `refusal` | new: the fixed code of the last refusal, one of `RefusalCode`; only when the caller's model ended the call |
