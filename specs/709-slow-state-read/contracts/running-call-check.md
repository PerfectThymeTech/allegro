# Contract: the check of a running call

This is the rule that the code, the tests and the documents follow. A call is running once it has
begun (`ready_at` is set) until it ends.

| Limit | Value |
| --- | --- |
| One check, including the identity | 0.9 seconds, as today |
| Longest time without a successful check | 5 seconds from the start of the first bad check |
| Pause between two checks of a repeat | 0.25 seconds |
| Age up to which a state may be used again without a new read | less than 0.5 seconds, as today, counted from the start of its read or write |
| Wait of sound for a new read | 0.1 seconds |

| Result of a check | Running call |
| --- | --- |
| Confirmed by any part of the call, with the identity where it is checked | goes on, and a repeat ends |
| No answer within the limit, any failed read, or no answer from the sign-in service | goes on with the last confirmed state; the check is repeated |
| Slot released, fenced or with another owner; identity changed, wrong or expired | ends at once |
| Stopped or time over, known to the runtime itself | ends at once, without the store |
| 5 seconds without a confirmed check | ends as `authority_unavailable` |

| Part of the call | No repeat, state is fresh | No repeat, state is older | During a repeat |
| --- | --- | --- | --- |
| Sound and text that is ready | goes out, no read | waits at most 0.1 seconds for a shared read | goes out without waiting |
| The check before a tool or a request to the model | begins, no read | waits for a check that succeeds | waits for a check that succeeds, until the agent's time is over at the latest |
| A text conversation that waits for the model | waits, no check, as today | the same | waits, but ends with the repeat if the call was given up, refused or stopped |
| The check once per second | reads | reads | waits for the repeat |
| A write to the store | as today | as today | as today: it has its own limit, and a failure can end the call |

A check that succeeds is enough for the part that waited for it, also if it took longer than 0.5
seconds. A healthy call reads the store no more often than before this rule. The repeat belongs to one call:
a repeat of another call doesn't make this one wait.

Before a call is running, a check that is slow or fails ends the start, as today.

The newest confirmed state counts. An answer doesn't replace the one of a read that began later or
of an own write.

Compatibility: Messages to the browser and the console keep their form, and no code or reason is new. A call that ends because no check succeeded now always gives `upstream_unavailable` with the reason `authority_unavailable`, also while an agent works; until now it could also give another existing reason, such as `model_unavailable`, `runtime_unavailable` or `internal_error`. Calls that ended after one bad check now go on, and a call without any successful check ends after about 5 seconds instead of about one.
