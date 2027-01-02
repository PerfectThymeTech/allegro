# Research: Calls and their sound stay on time when the database is slower

## Trial

The design was built in a scratch copy outside the branch. The real store wasn't part of it.

**Capacity test of #735** (pull request #753), five calls for 30 seconds, database 0.1 seconds slower, one
run each. Computer: AMD EPYC 7763 with 4 processors and 16 GB; the runtime limited to half a processor and
1 GB.

| | Before | Trial |
| --- | --- | --- |
| Calls that held | 4 of 5, one ended with `authority_unavailable` | 5 of 5 |
| Sound in, half / 90 % / 99 % | 9,581 / 9,741 / 9,824 ms | 1 / 1 / 3 ms |
| Sound out, half / 90 % / 99 % | 1 / 576 / 1,060 ms | 1 / 2 / 3 ms |
| Time added to an answer, half / 90 % / 99 % | 4,669 / 6,740 ms / none | 546 / 1,624 / 1,637 ms |
| Reads / writes / repeated writes per second | 15.3 / 4.2 / 1.5 | 6.7 / 2.7 / 0.0 |

The tool still says that a copy carries no call at this speed, because the time added to an answer misses
the tool's own limit. That limit isn't part of this issue.

After these runs, the trial only lost a few lines and got one correction: words at the very moment the
call starts weren't stored. `test_user_speech_renews_idle_although_capture_forwarded_less_audio_than_live_counted`
in `tests/contract/test_voice_endpoint.py` found it, and passes unchanged since.

**Independent check**: a separate agent read the design and the trial, without running tests. It found two
faults. Both were corrected in the trial, and a test for each failed without its correction. @marvinbuss
took both corrections into the design (Q4 and Q5):

- A late answer of a write could hide a refusal that another copy stored with the same time. In the trial, a write with an equal time
  only replaces the state that it started from.
- The sweep could hold the turn for longer than 10 seconds, because each of its steps had its own limit. In the
  trial, one limit counts for all steps.

**Single cases**, with a store in memory:

| Case | Today | Trial |
| --- | --- | --- |
| A write is always going on, 60 pieces of sound, each read takes 0.1 seconds | a piece waits 0.1 seconds | no piece waits |
| Storing the silence clock fails three times while the caller speaks | the call ends | goes on; silent only after the full time from the last words |
| 31 pieces of words in 4 seconds | 31 writes | 2 writes |
| An older read answers after a newer write | the newer state stays | the newer state stays |
| The closing starts after words that couldn't be stored | the call has already ended | the closing starts |
| The slot is released elsewhere | ends with the same check | ends with the next check |

**Existing tests**: the [plan](plan.md#tests) names those that need another setup and says why.

## Decisions

**D1: Equal times.** Two states can carry the same `utcHighWater`. Then the state of a write counts from
its end and that of a read from its start, so a read that began before the write ended can't undo it.
A written state only replaces the state that it started from, because another copy can have stored a later
one with the same time (Q4).
Raising the stored time by a microsecond was tried and dropped: with a clock that stands still, the next
check failed as `clock_unavailable`.

**D2: The start of a call still reads first.** A known state can be 5 seconds old. It could show a full
record although another copy has just ended a call, and refuse the new one.

**D3: After a write without an answer, the store is asked.** The issue drops the read after a *confirmed*
write. Without an answer, only a read shows whether the write happened. Today's code does the same.

**D4: One lock instead of a queue that joins changes.** Joining several changes into one write would save
more, but needs more code, and #767 removes the shared record. The price is that a hanging write holds up
the others.

**D5: After a failed write of the silence clock, the next words try again at once,** not after 2 seconds.
The issue asks for it. Each try has a limit of 1 second, and only one runs for each call.

**D6: The release of a slot keeps its turn while it is verified.** The verification is local and doesn't
wait for another service.
