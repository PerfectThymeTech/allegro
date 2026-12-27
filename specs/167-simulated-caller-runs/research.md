# Research: Console v2 · Simulated callers: runs and results

Checked in the code on 2026-12-27.

| Decision | Reason | Not chosen |
| --- | --- | --- |
| A caller is a second kind of item in `evaluation-run-v1` | #169 puts cases and callers into one run, and queue, places, cancel and recovery work on items | A run of its own kind, as tries have: a second queue |
| `callers` holds each caller's judges once | Callers have different judges, and one list for the whole run can't say which | Judges in each item: the same list up to ten times for each caller, in a document that is written after every step |
| Messages of a run go to the partition of the run and are only created | The document of the run then changes only at the start and the end of a conversation | One batch with the ETag of the run, as for tries: three conversations at once would conflict on every message |
| One pure function for all numbers | One place decides, and a table of cases can test it | Counting in the page or in a query |
| Numbers are counted at each read | Results never change after a run is scored, and a run has at most 200 conversations | A stored summary: a second truth |
| Whether a judge can block, threshold and name come from the version that the run keeps | That is what the run was judged with | The latest version: a later change would change an old result |
| Rates are compared in whole numbers and shown rounded down | 94.9 % must not look like 95 % | Comparing rounded numbers |
| The page sends the total that it shows | A caller added meanwhile would start more than the editor saw | Sending a list of callers: the issue wants all of them |
| Ask again every 5 seconds | A conversation takes minutes. #156 uses 2 seconds for single messages | Push from the server: a second way to update a page |
| **Try it** on the Judges page stays with cases (Q7) | Nobody asked for it | Offering conversations of callers there |

## Findings

- The runtime needs no change. Its path for judges takes the number of turns, a transcript, a scenario
  and an expected outcome without a length limit of their own, and the path for the caller's messages is
  that of #156.
- In a finished conversation only the last caller message can be without an answer: it was never sent, or
  the caller's minutes ended while waiting. The runtime's judges accept fewer turns than the trace has,
  also 0, but not more. A judge that reads the trace may still see calls of an unanswered turn and
  name that turn. That is right, and the dialog shows its message.
- `converse` checks once for each turn whether it may go on, and the engine before every attempt.
- `judge_fits` picks the judges of a caller. Dataset runs already leave out judges that are only for
  callers. Whether a judge can block is a setting that every judge has.
- **Correct handover** already answers "doesn't apply" when no agent is expected.
- Scoring also works for cancelled and stopped runs: it scores what has finished and marks the run when
  it has ended.
- The query for runs that still need scores looks only for `judges`. It has to look for `callers` too.
- For a dataset case that broke, nothing stored says whether **Correct handover** would have applied. The
  counting takes it as an error. That can't affect runs with callers only, and #169 decides it for datasets.
- Callers can't be switched off, only archived. Old ones can have the channel `both`. They aren't text
  callers until someone saves them, as in #156.
- The refusal `limit_reached` already means both too many conversations and a full queue. The page checks
  the first before the start, and a changed total is refused before the limit is checked. So after a click it
  means the queue.
- No page for dataset runs exists on `main`, so no other page shows runs with callers.
