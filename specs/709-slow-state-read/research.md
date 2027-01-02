# Research: One slow read of the stored state doesn't end a running call

## What ends the call today

- `watch` checks once per second with a limit of 0.9 seconds, `check_media` with 1 second. Both
  turn every slow or failed read into the end of the call.
- `check_work` has the whole time of the agent, but a failed read ends the work and the call.
- `gpt_live.py` replaces the reason, so the cause can't be seen in the log.
- The run of 2 January can't tell whether its read was slow or refused. That is the gap that
  User Story 3 closes.

## Trial of the design

The results come from a scratch copy outside the repository, with real endpoints and stand-ins
for the store, the voice service and the model. Nothing was measured in `int`.

| Case | Today | With the planned change |
| --- | --- | --- |
| Voice call, one slow or failed check, 20 pieces of sound | ends with an error | all 20 arrive, no piece waits 0.5 seconds, one line `recovered` with the right cause and the ID of the call |
| Simulated caller, the same | ends with an error | the same as the voice call |
| Text, one slow or failed read at each of the first six reads after the start | error or empty answer | complete answer |
| No successful check | ends after 1.0 seconds (slow) or at once (failed) | ends after 5.0 seconds, one line `unavailable` with the cause, slot freed |
| One slow check, then another owner, time over, wrong identity or a stop | not tried | ends with the next answer, about 1.6 seconds after the bad check began |
| Sign-in service away for a short time | not tried | goes on after 0.5 seconds |
| Sign-in service away for longer | not tried | ends after 5.0 seconds with `sign_in_unavailable` |
| Causes that alternate | not tried | the last one is named |
| A text in the error of the store | not logged | not logged |

- **Counter-proof.** The 18 trial tests of the first four rows pass with the change and fail with
  today's code.
- **Existing tests.** The tests of admission and the log passed (192) except one that expects the
  old end after about a second. In a longer run, a second one failed: its outage of 4 seconds no
  longer ends the call. With an outage of 9 seconds it passes unchanged. The plan names both.
- **Found while analyzing the design.** Ten existing tests in
  `tests/contract/test_voice_endpoint.py` failed with the first version: a stopped call waited for
  a shared read, and the end got another reason. They pass since a stopped call is refused before
  any read. Small trials also confirmed the end of a repeat by another check and the line of a
  repeat that is cancelled at once.
- **Overlapping reads and writes.** A simulation of the rule in D8, not of the code, ran 60,000
  random sequences of reads, own writes, lost answers and releases for two calls. No call fell back
  to an older state or got a wrong refusal. Without the own writes, without the read that confirms
  a lost answer, or if overlapping reads were kept, calls did fall back. A second simulation
  compared the reads with today's rule. Without using a read from during a write again, a healthy
  call read more often than today. With it, no sequence did, and no call fell back (Q14).
- **A silent model in a text conversation.** With the first version of the plan, if the store fails while the model writes nothing, the
  call stays open until the model answers or the agent's time is over: 20 seconds in the trial,
  which kept the model silent for that long. If the work stops with the repeat, it ends after 5.0
  seconds, or 0.26 seconds after the bad check if the call is stopped, and the browser gets the
  reason. The plan now does this (Q11).

**Not tried**: that a tool and a model request use a fresh state without a read, and that
`authority_unavailable` stays the reason while an agent works. Both came after the trial; in it,
each of these checks made its own read. T002 and T003 test them.

**Not covered**: the real store and sign-in service, two calls that share one failed read, a call
that ends during a disturbance and the line it writes, and most of the backend tests. The
tasks add tests for the shared read and the ending call, and CI runs all tests.

## Decisions

**D1: One repeat for each call, shared by its parts.** Rejected: each part repeats its own check.
There would be several starts of the 5 seconds, several lines for one disturbance, and more load on
a store that is already slow.

**D2: Sound waits at most 0.1 seconds for a read.** Rejected: waiting for the whole check. The
caller would hear a gap of up to 0.9 seconds. Rejected: never waiting. Each refusal would then be
noticed only after the next piece of sound.

**D3: A tool or a model request begins with a fresh state, otherwise it waits.** This is
@marvinbuss's [choice](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295871524),
because the time to the answer is a target of its own
([#596](https://github.com/PerfectThymeTech/allegro/issues/596)). Rejected: a read before each of
them, as first planned. It costs time in every healthy call, and recording the attempt reads the
store again anyway. Rejected: beginning with an older state or during a repeat. They could then act
for a call that was withdrawn.

**D4: The repeat covers the identity too.** Otherwise a successful read would end the disturbance
while the sign-in service is still away, and the 5 seconds would never be over.

**D5: The pause of 0.25 seconds.** A store that refuses at once would otherwise be asked without a
break. It still allows about 20 attempts in 5 seconds.

**D6: Only raising the limit to 5 seconds.** Rejected: a read that hangs would use up all the time,
although the next one may succeed at once, and a failed read would still end the call.

**D7: A given-up call stays given up.** Rejected: saving it if the store answers again before the
end is stored. Its parts would then disagree about whether the call goes on.

**D8: The order of reads doesn't matter, only own writes do (Q13).** The code allows this:
`verify_transition` never undoes a fence or changes the owner, and only the sweep and the manual
recovery write to slots of others, to fence and release them. Rejected: the first version, in which
the read that began last counted for everything. It ignored a late answer that said that the slot
was released. Rejected: letting each check use only its own answer. An answer from before an
interruption could then let parts of the interrupted answer through.
