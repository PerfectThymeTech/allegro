# Research: response time and trend

Read in `main` at `a8d69c6` and in #529 at `fc6ad9b`.

| Question | Decision | Why | Not chosen |
| --- | --- | --- | --- |
| When are the numbers calculated? | In the write that marks a run as scored | Then all results exist, and the page never sees a scored new run without its numbers | When the last conversation ends: the pass rate isn't known yet. When the page opens: the issue forbids it |
| Which runs are in a line? | Published versions and own drafts, up to the shown run (Q1) | It shows the way over several versions and ends with the number on the page | Only published versions, or only the shown one |
| How is a line read? | The last eight values of each number, with one query each | A run without voice turns doesn't take a place in the line of the response time. The conditions, partition and order are those of `DATASET_RUN` | Reading eight runs. One query for both numbers: a gap in one would shorten the other |
| Which turns count? | The agent is heard after the caller has stopped (Q2) | It is how long a caller waited, as in the numbers of real calls (#350) | Counting early answers as 0 |
| Which percentile rule? | Nearest rank | It gives a wait that really happened, and can be checked by hand | Interpolation, histogram buckets as for real calls |
| What about older runs? | They stay as they are | The issue leaves them out | Calculating them when they are read |

## Facts about the existing code

- `Message` has the start and the stop of each spoken part since #363, and the calls of a run store them (#513).
- `summarize` counts a run as scored only when `judged_at` is stored.
- `RunDetails` has no fields of the stored run that the API doesn't show, so the new object changes no response.
- Stored records refuse unknown fields. An older image can't read a run with the new object.
- `sparkline` and the text of a line come from the Overview, and `MIN_TURNS` from the card for real calls.
- #529 changes which conversations count for the pass rate, in `RunSummary.share`. Nothing else here depends on it.
