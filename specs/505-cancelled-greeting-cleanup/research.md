# Research: A call stopped after a cancelled greeting ends cleanly

All numbers come from scratch copies outside the repository, with the in-memory
store of the tests. Nothing was measured against Cosmos DB. That gap A caused
the failed CI run is very likely, not proven: its log doesn't name the open item.

## What was measured

| Case | Before | With the planned fix |
| --- | --- | --- |
| Gap A, unit test for a model and a tool request | attempt stays open | settled as unsent |
| Gap A, unchanged load test, service blocked for 0.5 s after the 1st or 3rd greeting's note | `'pending' == 'complete'`, as in the failed run | five times `complete`; the new check counts 4 sent and 1 withdrawn |
| Gap B, stop while the settlement holds the lock for 0.3, 2 and 6 s | `pending` at once (15 of 15) | `complete` after 0.3, 2 and 6 s (15 of 15) |
| Record can't be reached from the note on | `pending` after 10.0 s, GPT-Live closed after 1.0 s | the same |

The gap A test also holds the later read back for up to a second. The dropped
first design fails there, because its cancel waits for that read.

On the final version, 1131 unit, 57 integration and 358 voice and load tests
passed, including scratch tests. 20 tests of `test_create_voice_samples.py` could
not run, because the scratch copy lacks the script they load.

The gap B test fails again without the settlement's own task, and also without
the second try to mark the end. A greeting that was never noted didn't occur in
the runs; the load test counts it by its number of attempts.

## Decision: settle in own tasks, and let the stop wait for the lock

A task that nobody cancels finishes the settlement. It asks for the session's
lock before the stop does, so marking the end waits for it.

Rejected:

- **Read the slot again inside `_withdraw`.** This was the first design. The
  cancel waits for that read, and the voice stop waits for the cancel before its
  ten seconds start. With an unreachable record the stop took 19.3 instead of
  10.0 seconds, which FR-003 forbids.
- **Wait for the tasks at the start of the close.** With an unreachable record
  this would use up the ten seconds before GPT-Live is closed.
- **Wait for the tasks separately, later in the close.** Without a second try to
  mark the end, a settlement of 2 seconds still ended with `pending`. With it,
  the separate wait changed nothing.
- **Give the read a longer time, or let the stop try again later.** Both make a
  limit longer or repeat work instead of closing the gap.
- **Correct only the greeting.** Answer Q2 decided against it: all model and tool
  requests share this code.

## The limit recorded for #396

The research of #396 lists under
[Limits that stay](../396-greeting-first-request/research.md#limits-that-stay):
"When the store doesn't confirm a cancelled attempt in time, the attempt stays
recorded and blocks its place until the session ends, as before." With this fix
that limit is gone, as long as the record can be reached again within ten
seconds. Its other limits stay.

## Limits that stay

- If the record can't be reached within the limit, the attempt stays open and
  the stop reports `pending`, as today. The late settlement tries again until its
  ten seconds end and the stop waits for it. So a stop also takes its full ten
  seconds when the record refuses every read at once (before the review: 0.15 s).
  If the record is back after 2 s, the stop takes 2.0 s and reports `complete`.
- A write whose result is unknown could still arrive after the late settlement
  has read the slot. Then the attempt stays open, as today.
- A tool request that is cancelled after its note was confirmed, but before it is
  sent, isn't settled as unsent. This is other code (`capability_client.py`) than
  the two gaps here, and was found by reading, not by a test. No environment runs
  tools today, so it stays a known limit. Correct it when tools are introduced.
- The settlement of a note that was confirmed in time still runs before the cancel
  returns, as today. Whether a stop can then take longer than ten seconds wasn't
  measured; this fix doesn't change it.
- A stop that gets the lock before the late settlement marks the end first. Since
  the review it marks the end again after GPT-Live and the model requests are
  closed, and so waits for the settlement. A voice test covers this. A text turn
  uses the same code, but has no test of its own for it.
