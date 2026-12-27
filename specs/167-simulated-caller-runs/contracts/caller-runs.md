# Contract: runs with callers

There is no new endpoint. These are the interfaces that change: the services that the page and #169 use,
and the stored format in [data-model.md](../data-model.md).

## For the page

| Call | Role | Answer or refusal |
| --- | --- | --- |
| overview, for a number of conversations | editor, tester | text callers, voice callers that are left out, estimate, the open run with its counts, and the latest ended run with its summary |
| start, with 1 to 10 conversations for each caller and the total that the page shows | editor | the run. `invalid`: no text caller, or a number outside 1 to 10. `limit_reached`: more than 200 conversations, or a full queue. `conflict`: another total, or an open run with callers. `unavailable`: no live version or no storage |
| cancel, with the number of the run | editor | the run. An ended run stays as it is. `not_found`: no such run with callers |
| conversation, with the number of the run and the position of the item | editor, tester | caller, ending, messages and all results. `not_found`: no such conversation of a caller |

Without the role the answer is `forbidden`, before anything is read. The total is
compared before the limit of 200, with the same list of callers. After a `conflict` the page reads the
overview again, which shows the new total or the open run.

## For #169

- `EvaluationRuns.start` and `estimate` take datasets, a number of conversations for each caller, or both.
- `run.judges_of(item)` gives the judges of an item, for both kinds.
- The pure function in `services/run_summary.py` takes any run, its results and its judge versions.

## To the judges

The request to `POST /v1/evaluation/judge` keeps its form. For a caller, `scenario` is the summary,
`expectedOutcome` holds the success criteria, one per line, and `expectedAgent` is missing.

Compatibility: calls of `start` and `estimate` with datasets only keep working, and dataset runs, tries, permits and judge requests keep their exact form. The runtime of #156 works without a change. An older management app can't read runs with callers: its engine skips and logs them, but its list of runs fails. No environment has the evaluation setting, so none is affected, and the setting stays off while an older app runs.
