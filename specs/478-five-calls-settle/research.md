# Research: Five calls can store their changes at the same moment

All numbers come from a scratch copy outside the repository, with the
in-memory store of the tests. Nothing was measured against Cosmos DB.

## The retry limit is a real defect

If only the first read of five calls is in step, as the issue describes, all
five succeed with four tries. The defect needs calls that stay in step in every
round, so that one wins per round:

| Tries | Take a slot | Settle a request | Free a slot |
| --- | --- | --- | --- |
| 4 | 1 of 5 fails | 1 of 5 fails | 4 of 5 fail |
| 5 | all succeed | all succeed | 4 of 5 fail |
| 8 | all succeed | all succeed | 1 of 5 fails |
| 9 | all succeed | all succeed | all succeed |
| 10 | all succeed | all succeed | all succeed |

The planned regression failed with four tries when a request was settled
(`authority_conflict` for one of five) and with five and eight tries when a slot
was freed. It passed with nine and ten.

## Decision: ten tries

A call that ends writes twice to free its slot, so five calls write ten times.
One call loses at most to the eight writes of the other four. Nine tries are
therefore the minimum, and ten leaves one spare.

Ten isn't a guarantee for every case. The heartbeat and the sweep write to the
same record, and a call can write other changes in between. Its deadline stays
the final limit.

## The failed merge queue run

[Run 52235843761](https://github.com/PerfectThymeTech/allegro/actions/runs/52235843761)
didn't fail because of the retry limit. The calls of that test share one event
loop and a store that never yields between read and write; no conflict was
measured.

The test releases five answers, waits 0.2 seconds and ends the calls. A fifth
request that is settled after 0.25 seconds gives the same result as in the merge
queue: four calls `stopped`, the fifth `cleanup_pending`. Why it was late there
isn't proven. A busy runner is likely.

## Decision: wait for the requests

`hold_greeting` and `finish_greeting` already exist for this reason in
`tests/contract/test_voice_endpoint.py`. Measured with both:

| Case | Result |
| --- | --- |
| Old wait of 0.2 seconds, requests run 0.3 seconds longer | Fails as in the merge queue (`'pending' == 'complete'`) |
| Corrected test | Passes 20 of 20 |
| A request is never released, or its settlement fails | Fails: the condition isn't reached |
| A greeting is spoken late | Fails 3 of 3, through the unchanged check |

No other test in that file waits for a fixed time before it ends calls. The
`time.sleep(0.05)` is the step of a loop that waits for a condition for at most
five seconds.

The correction doesn't cover a request that *starts* late. A delay of 0.35
seconds before it gives a different failure (four requests instead of five),
which the merge queue didn't show.

## Rejected alternatives

- **Eight tries**, as the issue suggests: one of five calls that end in step
  still keeps its slot.
- **Waiting between tries**: ruled out by the issue, and it isn't needed.
- **A setting for the number**: nobody has a reason to change it per
  environment.
- **A longer fixed wait in the load test**: it only makes the same failure rarer.
