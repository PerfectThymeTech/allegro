---
feature: 128-charts-audio-visuals
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

## Q1: Reading the traffic peak

**Question:** Should the traffic chart show voice below text, with the legend in the header and a dashed marker labelling the busiest hour on the combined top line? (FR-003)

Why it matters: At 16:00, readers should recognise 101 as the total of 63 voice and 38 text conversations, not the text count or the current time.

**Recommended:** Option A - This matches the issue’s example and keeps the peak beside the data it describes. Distinct patterns and a keyboard-accessible “Show data” table make both series readable without colour.

| Option | Description |
| --- | --- |
| A | Label the combined peak directly on the stacked chart, with the two series named in the header. |
| B | Lead with a separate peak summary above the chart, keep the dashed marker at that hour and put the legend below the plot. |
| Short | Suggest another layout in five words or fewer. |

Reply on [PR #283](https://github.com/PerfectThymeTech/allegro/pull/283)
with `@copilot Q1: A`, `@copilot Q1: B` or a short alternative.
`@copilot Q1: yes` accepts the recommendation.
