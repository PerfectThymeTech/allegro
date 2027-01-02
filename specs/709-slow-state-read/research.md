# Research: One slow read of the stored state doesn't end a running call

## What ends the call today

- `watch` checks once per second with a limit of 0.9 seconds, `check_media` with 1 second. Both
  turn every slow or failed read into the end of the call.
- `check_work` has the whole time of the agent, but a failed read ends the work and the call.
- If the sign-in service gives no answer, the error is the same as for a wrong identity.
- The run of 2 January can't tell whether its read was slow or refused.

## Trial of the smaller design

The results come from a scratch copy outside the repository, with real endpoints and stand-ins
for the store, the sign-in service, the voice service and the model. The real store wasn't part of it.

| Case | Result |
| --- | --- |
| One slow or failed check, voice call and simulated caller, 20 pieces of sound | all arrive |
| No answer for 3 seconds, sound every 0.02 and every 0.1 seconds | all pieces arrive (300 and 60); one is at most 0.31 seconds late; one line `recovered` with the right cause |
| No answer for 30 seconds, with sound | ends 4.0 to 4.4 seconds after the first bad check began as `authority_unavailable`, one line `ended` |
| The same without sound | ends 4.5 to 4.9 seconds after the first bad check began, that is 5 to 6 seconds after the last good one |
| Released, fenced or changed identity after a slow check | ends about 0.5 seconds after the store answers again, each with its own reason |
| Time of the call over while the store is slow | ends 0.2 to 1.0 seconds later |
| The caller hangs up during a disturbance | one line `ended` |
| Sign-in service silent once | goes on, one line `recovered` with `sign_in_unavailable` |
| Text conversation, one bad read at each of the first three reads | complete answer |
| Two own writes whose answers arrive in the wrong order | the newer state stays |

**Existing tests.** Of the 204 tests in `test_admission.py`, `test_observability.py` and
`test_slot_release_failures.py`, 201 passed. One of them, the store outage, had its outage made longer
first. The other three failed as expected: they also need another setup, and the plan says why.
The 1005 tests in `test_voice_endpoint.py`, `test_text_endpoint.py`, `test_conversation.py`,
`test_workload_identity.py` and `test_slot_release_failures.py` all passed. Both runs used the
final version of the trial.

## Decisions

**D1: Sound doesn't ask again for half a second after a failed read.** This is an addition to
@marvinbuss's text. Without it, each piece of sound waited 0.3 seconds for a slow store. In the trial, only
41 of 300 pieces arrived, and the call ended after 3 seconds with `capacity_unavailable`.

**D2: The line also says when the call ended for another reason during a disturbance.** With sound
running, its check can reach the 5 seconds first and end the call. `watch` is then stopped, and
without this line the log wouldn't name the cause.

**D3: A state that overlapped an own write isn't kept.** `main` has this rule for reads. For writes
it is new, because their state is now kept as well. In the trial without it, the state from before a
call was ready came back and refused its sound. With it, both overlapping writes may go unkept. The
next check then reads the store, as today.

**D4: No answer from the sign-in service is its own error.** Otherwise it would count as a wrong
identity and end the call at once.

**D5: Three corrections from the independent check.** A call that the runtime had stopped still waited
for a read, and without a confirmed state it got the wrong reason. A repeat in the work of an agent got the whole time
of the work, so it could last longer than 5 seconds. And a call that was stopped or fenced
during its first bad check had no line in the log. All are fixed in the trial, each with a test.

**D6: The first, larger design was built and replaced.** Its parts shared one repeat for each call, and it had
rules for overlapping reads. It needed almost 500 new lines in `admission.py`. It stays in the history at
[`3b516733`](https://github.com/PerfectThymeTech/allegro/commit/3b516733203ec031bd037e772949c012b684c311).

**D7: Rejected: only raising the limit to 5 seconds.** A read that hangs would use up all the time,
although the next one may succeed at once, and a failed read would still end the call.
