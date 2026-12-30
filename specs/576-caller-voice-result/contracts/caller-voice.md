# Contract: the end of a simulated caller's side

This adds one case to `WS /v1/evaluation/caller-voice` in the
[contract of feature 363](../../363-voice-callers/contracts/caller-voice.md). Messages, fields
and the sub-protocol `caller.simulated.v1` stay the same.

## Close without `ended`

After `stop` or at the time limit, the runtime closes the voice session, sends `ended` and then
closes the connection with 1000. It gives `ended` one second. If `ended` can't be sent in that
time, the console gets only the close with 1000, whose reason is `stopped` or `time_limit`.
Before this change, it got a close with 4502, after an `error` if that could still be sent.

## What the console does then

| The call ended with | The console |
| --- | --- |
| `stop` | notices nothing. It sends `stop` only when its call is over, and reads nothing after it |
| the time limit | takes the call for a broken one: it fails with the reason `conversation_broke`, and a part that wasn't finished isn't kept. With `ended`, the reason is `time_limit` and that part is kept |

So at the time limit the runtime logs `success` with `time_limit`, while the console shows that
call as ended with an error.

Compatibility: The console treats `error`, a close with 4502 and a close with 1000 without `ended` alike, so its result is the same as before this change. Runtime and console can be deployed and rolled back in any order.
