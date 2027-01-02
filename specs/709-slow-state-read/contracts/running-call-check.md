# Contract: the check of a running call

This is the rule that the code, the tests and the documents follow. A call is running once it has
begun (`ready_at` is set) until it ends.

| Limit | Value |
| --- | --- |
| One check, including the identity | 0.9 seconds, as today |
| Longest time without a successful check | 5 seconds from the start of the first bad check |
| Pause between two checks of a repeat | 0.25 seconds |
| Age of the state that sound may use without a new read | 0.5 seconds, as today |
| Wait of sound for a new read | 0.1 seconds |

| Result of a check | Running call |
| --- | --- |
| Confirmed by any part of the call, with the identity where it is checked | goes on, and a repeat ends |
| No answer within the limit, any failed read, or no answer from the sign-in service | goes on with the last confirmed state; the check is repeated |
| Slot released, fenced or with another owner; identity changed, wrong or expired | ends at once |
| Stopped or time over, known to the runtime itself | ends at once, without the store |
| 5 seconds without a confirmed check | ends as `authority_unavailable` |

| Part of the call | During a repeat |
| --- | --- |
| Sound and text that is ready | goes out without waiting |
| A tool, a request to the model, a step of an agent | waits for a confirmed check, until the agent's time is over at the latest |
| A write to the store | as today: it has its own limit, and a failure can end the call |

Before a call is running, a check that is slow or fails ends the start, as today.

The newest confirmed state counts. An answer doesn't replace the one of a read that began later or
of an own write.

Compatibility: Messages to the browser and the console keep their form, and no code or reason is new. A voice call that ends because no check succeeded now always gives `upstream_unavailable` with the reason `authority_unavailable`; until now it could also give `model_unavailable` or `internal_error`. Calls that ended after one bad check now go on, and a call without any successful check ends after about 5 seconds instead of about one.
