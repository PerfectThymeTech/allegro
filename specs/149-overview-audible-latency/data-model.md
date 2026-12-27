# Display data

Nothing is stored. The card comes from the two accepted answers in
[#148](../148-overview-kpis/data-model.md#accepted-answers); its texts stay in memory for 60
seconds. The column comes from the records that the Conversations page reads.

## Card

`turns`, `p50Ms`, `p95Ms` and `p99Ms` are those of `totals.latency.audible` in the current
period: all timed voice turns of the conversations started in it. The first row that applies
counts.

| Case | Value | Next to it | Percentiles |
| --- | --- | --- | --- |
| The read failed, or `latency` is missing in either answer | — | "Latency data unavailable", **Retry** | None |
| No timed turn, and `byChannel.voice` is zero or missing | — | "No voice calls in this period" | None |
| No timed turn after voice calls, or `turns` below 20 | — | "Needs at least 20 voice turns" | None |
| `turns` from 20 to 99 | p95 | Change | p50, p95, and "p99 — · needs at least 100 voice turns" |
| `turns` from 100 | p95 | Change | p50, p95, p99 |

Change, from `now = p95Ms` and `before = p95Ms` of the earlier period:

| Case | Text | Judgement |
| --- | --- | --- |
| Fewer than 20 timed turns before, or none | "No earlier data" | None |
| `now − before` rounds to 0.0 s | "No change", then the comparison | None |
| Below zero | "▼ 0.3 s, better", then the comparison | better, green |
| Above zero | "▲ 0.3 s, worse", then the comparison | worse, red |

The comparison is that of the neighboring cards, such as "vs. yesterday". Milliseconds become
seconds with one decimal, halves away from zero, once and only for display.

A value is above the target when its milliseconds are greater than
`1000 × VOICE_ANSWER_TARGET_SECONDS`. Exactly 2,000 isn't.

Each percentile has a text, such as "p99 2.6 s · above target", its bar as a percentage and
whether it is above. Bars and marker share one scale: the largest shown value or the target,
whichever is greater. A percentile without a value has no bar.

## Page state

`OverviewKpiState` gets two values, cleared and written with its figures:

- `latency`: the texts of the value, its change and its explanation, as for the other cards,
  the percentiles and the position of the marker.
- `latency_error`: "Latency data unavailable" or empty.

The numbers of turns stay on the server. A refused user gets the failure, without values. If an
automatic refresh removes a focused **Retry** of this card, the card takes the focus, also when
only the latency had failed. The announcement ends with, for example, "Audible latency, p95:
1.9 s, down 0.3 s, better vs. yesterday." and leaves it out when the card is unavailable.

## Column

`Row` gets `audible`, the text, and `slow`, whether it is above the target.

| Record | Shown |
| --- | --- |
| `latency.audible` with a value | "1.9 s", or "2.6 s above target", for any number of turns |
| Still running, with a value so far | The same |
| Text conversation, `audible: null`, or no `latency` | — |
