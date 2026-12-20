---
feature: 288-distinguish-chart-series
gate: clarify
round: 1
status: answered
---

# Clarification: round 1

The [previous Q1](https://github.com/PerfectThymeTech/allegro/blob/01712a5a8d45ff7b67f2b6f037b96763735efe51/specs/288-distinguish-chart-series/questions.md)
was superseded without an answer. Issue #288 requires rejection before rendering.

## Q2: Confirm the existing Voice/Text layout

**Question:** Should the header legend still show Voice (solid) then Text (dashed), matching the “Show data” columns Time, Voice, Text, Total? (FR-002)

Why it matters: Readers should be able to match each series to its counts by name alone.

**Recommended:** Option A - This is the existing gallery layout. At 16:00, Voice 63 and Text 38 still add up to the marked peak of 101.

| Option | Description |
| --- | --- |
| A | Confirm the unchanged layout and reading. |
| B | Identify a mismatch in this description of the existing gallery. |

**Answer:** [Q2: A](https://github.com/PerfectThymeTech/allegro/pull/293#issuecomment-7896975456)
confirms the existing legend, accessible column order and combined peak.
Clarification only; implementation is not approved.
