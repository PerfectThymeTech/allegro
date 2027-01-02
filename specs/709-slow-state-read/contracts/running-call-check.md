# Contract: the check of a running call

| Value | |
| --- | --- |
| Time for one check once per second, with the identity | 0.9 seconds, as today |
| Pause after one that was slow or got no answer | 0.25 seconds |
| Longest time since the last successful check | 5 seconds, counted from its start |
| Age up to which a confirmed state is used without a new read | less than 0.5 seconds, as today |
| Wait of sound and other output for the store | 0.3 seconds while a confirmed state is less than 5 seconds old, otherwise 1 second as today |

| Who checks | The read is slow or fails | Confirmed refusal |
| --- | --- | --- |
| Once per second (`watch`) | tries again; ends the call as `authority_unavailable` when its last success is 5 seconds ago. No answer from the sign-in service counts the same | ends the call at once |
| Sound and other output (`check_media`, `check_output`) | the last confirmed state counts while it is less than 5 seconds old, and for half a second without a new read | ends the call at once |
| Work of an agent (`check_work`, the read of its slot in `perform`) | a failed read is repeated every 0.25 seconds, for 5 seconds at most and never longer than the work's own time. Recording an attempt stays as today | ends the work at once |
| Start, write, release | as today | as today |

- **The last confirmed state** is one per replica: the newest successful read or own write, with its
  time. As today, a read that overlapped an own write isn't kept.
- **What the runtime itself knows** counts first: a call that it has stopped is refused before any
  read, and the end of the time is checked against the last confirmed state.

Compatibility: Messages to the browser and the console keep their form, codes and reasons. Calls that ended after one bad check now go on, and a call without any successful check ends after about 5 seconds instead of about one.
