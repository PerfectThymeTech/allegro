---
feature: 288-distinguish-chart-series
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

## Q1: Duplicate names in the legend and table

**Question:** When two series names match after ignoring surrounding whitespace, should the chart reject the pair or show owner-approved replacement names in both the header legend and the matching “Show data” columns? (FR-001)

Why it matters: Readers need to identify each count by name without relying on colour or position.

**Recommended:** Option A - Reject the pair, just as for blank names. The chart cannot infer what each series means, and valid charts keep their existing layout.

| Option | Description |
| --- | --- |
| A | Reject duplicates before displaying either view. Keep the solid Voice and dashed Text keys in the header and Time, Voice, Text, Total in the keyboard-accessible gallery table. |
| B | Use two distinct owner-approved replacements in the same order in the header and table. Supply the names and which series each identifies; reject duplicates without an approved pair. |

Reply on [PR #293](https://github.com/PerfectThymeTech/allegro/pull/293) with
`@copilot Q1: A` (or `@copilot Q1: recommended`), or `@copilot Q1: B` with the names.
