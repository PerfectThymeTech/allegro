# Research: run a single case

Read on `main` at `4b49b19` with [#466](https://github.com/PerfectThymeTech/allegro/pull/466), and on the branch
of [#470](https://github.com/PerfectThymeTech/allegro/pull/470) at `250b248`.

| Decision | Reason | Not chosen |
| --- | --- | --- |
| One field `purpose` with `quality` and `single` | A run can't be both, and a new kind later is a new value | A second flag, which allows both at once; `quality: "single"`, which counts as true wherever the code asks for a Quality run |
| Still read `quality: true` | Costs one small rule, and stored Quality runs stay readable | Changing stored runs |
| Move target, check and copy into `services/run_target.py` | Both services need exactly the same, and a second copy of a security check can drift | Single runs inside `QualityRuns`, which would mix the total and the parts of a Quality run with one case |
| The store decides about the second single run | It already decides about long runs this way, safe against two starts at once | A check in the service only |
| Ask `run_summary` for the one conversation | It has the rule that the Quality page uses | A rule for the dialog |
| An own page state with `RunView` | It has reading, following, cancelling and the transcript. `DatasetsState` is large and #470 changes it | Adding it to `DatasetsState` |
| Two optional places in `conversation_dialog` | One dialog, unchanged for the Quality page | A second dialog |
| Button beside the case row | Works with the keyboard and is visible without opening the case | Inside the summary; inside the opened case |

## Findings

**A Cosmos query with a missing field finds nothing.** `c.purpose != 'single'` isn't true for a run without the
field. The queries therefore ask with `IS_DEFINED` for what may be missing.

**The Simulated callers page and the long-run rule ask for "no Quality run" and "callers".** A single run has no
callers, so it is in neither. The query for caller runs still excludes both marks to be explicit.

**`run_summary` can say "failed" before every score exists**, because one failed judge is enough. The dialog
waits until the run is scored, so that an answer never comes with half of its reasons.

**A run on a draft must be a Quality run today.** The model checks this. The rule changes to "has a purpose".

**A dataset with voice cases from before clips existed** is refused by the older pages and accepted for Quality.
A single text case of it can run too, so it is read as for Quality.

**The shared dialog shows only failed conversations today**, because its opener looks for the row of a failure.
Only this lookup is in the way, not the reading.

**The Judges page lists conversations of runs with datasets.** Single runs on the live version appear there for
trying a judge, like every other run. Runs on a draft appear only for their owner.

Nothing is left to clarify.
