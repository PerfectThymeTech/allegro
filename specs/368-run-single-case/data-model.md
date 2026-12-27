# Data Model: run a single case

No new container and no new kind of record. A run gets one field, and nothing else that is stored changes.

## Run (`models/evaluation_runs.py`)

| Field | Values | Rule |
| --- | --- | --- |
| `purpose` | absent, `quality` or `single` | Replaces `quality`. Left out when absent, so other runs keep their form |

- `single`: exactly one item, which is a dataset case, one dataset and no callers.
- `draft` needs a purpose.
- A stored `quality: true` is read as `purpose: quality`. New runs are only written with `purpose`.

Integrity: the purpose is set at the start and never changes. The store allows one open single run for each person and decides it together with the number of the run, with the ETag of the counter. The items, the counts and the end of a run are checked as today. The copy of a draft is deleted when the run ends, and after 24 hours at the latest.

Transition: no environment has stored runs, so nothing has to be changed. This app reads runs with the old mark. An older app can't read a run with `purpose`, see Recovery in [plan.md](plan.md).

## Queries (`adapters/evaluation_run_store.py`)

| Query | Finds |
| --- | --- |
| Quality runs (draft, version and, with #470, dataset) | Runs with either form of the Quality mark |
| Runs of the Simulated callers page | Runs with callers and without any mark |
| The open long run | Open runs with callers or the Quality mark, never a single run |
| New: newest single run | By person, dataset, version and case |
| New: open single run | By person, not ended |

## What the dialog shows (not stored)

The first match wins.

| State | When | Button |
| --- | --- | --- |
| Not run yet | No single run of this person for this case and version | Run |
| Waiting, The case runs | The run hasn't ended | Cancel run |
| Can't be read | It ended, but something of it is missing | Retry |
| Cancelled | The editor cancelled it | Run again |
| Stopped | With the reason: another version went live, the copy is a day old, or it couldn't start | Retry |
| Error | The conversation failed | Retry |
| Scoring goes on | Scores are missing | Run again |
| Passed, Failed, No verdict | The answer of `run_summary` for the conversation | Run again |
| Error | A judge that can block a release gave no result and none failed the case | Retry |

- With each run: its target, its time and, once it has ended, the conversation and the results that exist.
- The draft has changed if the content that the run tested isn't the content of the editor's draft now, or if
  there is no draft any more.

```mermaid
stateDiagram-v2
    [*] --> waiting: run this case
    waiting --> runs: a place is free
    waiting --> cancelled
    waiting --> stopped
    runs --> cancelled
    runs --> stopped: another version went live
    runs --> error: the conversation failed
    runs --> scoring: conversation ended
    scoring --> answer: Passed, Failed, No verdict or Error
```

## Refusals of a start

| Code | Cause | The dialog says |
| --- | --- | --- |
| `conflict` | `run`: another single run is open | Your other single run is still going on. Wait for it or cancel it |
| `conflict` | `dataset`: there is a newer version, or it was archived | The case has changed. Reload the page |
| `conflict` | `target`: the draft or the live version changed | The version has changed. Check it and start again |
| `invalid` | The draft has problems | The list of problems, as on the Quality page |
| `limit_reached` | Too many open runs | Too many runs are waiting. Try again later |
| `forbidden` | No editor | Only editors can run a case |
