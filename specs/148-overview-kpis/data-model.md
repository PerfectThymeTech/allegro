# Display data

Nothing is stored. Each result is derived from `RecordClient.aggregates()` and kept in
memory for 60 seconds.

## Periods

`now` is one UTC instant for both reads. Starts are included, ends are not.

| Range | Key | Bucket | Period | Compared with |
| --- | --- | --- | --- | --- |
| 1 h | `1h` | `5m` | `now` − 60 min to `now` | The 60 minutes before |
| 24 h | `24h` | `hour` | Today 00:00 to `now` | The same period one day earlier |
| 7 days | `7d` | `day` | 00:00 six days ago to `now` | The same period seven days earlier |

At exactly 00:00:00 the 24-hour period would be empty, which the contract refuses, so
it is then one second long.

## Accepted answers

`ended` is the sum of `byOutcome`, and `resolved` is its `resolved` entry; a missing key
is zero. An answer counts as unavailable when `potentiallyIncomplete` is true, when its
interval starts are not exactly those of the period, when `ended` is higher than
`total`, or when `total`, `ended` or `resolved` of the intervals don't add up to `totals`.

## Figures

Percentages are calculated from the exact counts and rounded once, halves away from zero.

| Case | Conversations | Resolved by agents |
| --- | --- | --- |
| Value | `total` with thousands separators | `resolved / ended`, "78%" |
| Change | `(total − earlier) / earlier`, "8%", neutral | Difference of both shares, "3 pts", better or worse |
| No conversations | "0", "No conversations in this period", no line | "—", the same text, no line |
| None ended yet | As usual | "—", "No conversation has ended yet", no line |
| Nothing to compare | "No earlier data": earlier `total` is 0 | "No earlier data": earlier `ended` is 0 |
| Rounds to zero | "No change" | "No change" |

The line has one point per interval, placed by its position in the period. Resolved by
agents leaves out intervals without an ended conversation and connects the others. One
point draws as a dot.

Its text names the interval length ("Per 5 minutes", "Per hour", "Per day") and the first,
last, lowest and highest point, for example "Per hour: first 2, last 9, lowest 0, highest
14" or "Per hour: first 50%, last 80%, lowest 50%, highest 90%". With one point, or when
all read the same, it says that value once: "Per hour: 14".

## Page state

`OverviewKpiState.range` is one of the three keys, `24h` at first. Each card holds value,
change (direction, amount, judgement), explanation, the line's text and its coordinates,
already scaled to the card. Labels and comparison texts follow from the range. The time
to the next refresh is 1 to 60 seconds: what is left of the kept result, rounded up, or
60 after a failure.

| State | Shown | Leaves it by |
| --- | --- | --- |
| Loading | Label of the selected range, no figures | The result for that range |
| Ready | The figures; they stay while an automatic refresh runs | Range change, or a failed refresh |
| Unavailable | "Metrics unavailable" and **Retry**, no figures | **Retry**, range change or the next refresh |

A result or failure for a range that is no longer selected changes nothing. A refused
user sees the same as after a failure, without any figure.

## Log event

`overview.kpis` with `range` (`1h`, `24h`, `7d`), `outcome` (`success`, `failure`) and
`duration` (`under_1s`, `1s_to_5s`, `over_5s`), once per runtime read of a range. Kept
results and refused users write nothing.
