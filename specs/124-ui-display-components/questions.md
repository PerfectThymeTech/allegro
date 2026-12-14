---
feature: 124-ui-display-components
gate: clarify
round: 3
status: answered
---

# Open questions: clarify round 3

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Rounds 1 and 2 (5 answers from PR comment 7709379394, 3 answers and the #189
coordination from PR comment 7710774002) are recorded in the spec's
`## Clarifications` section, FR-035 and FR-036.

## Q1: Stand-ins for #123's controls in this feature's gallery

**Question:** Who replaces the stand-ins that this feature's gallery uses for #123's chips, copy button and buttons (in facts values, card right slots and the three compositions) with #123's real controls, and when? (Assumptions, FR-032)

Why it matters: round 2 settled the handoff in one direction only (#123 moves to this feature's icons, cards and tiles, FR-036) and for **Retry** (FR-035); without a rule for the gallery's other stand-ins, neither pull request's tasks say who switches them, so plain text could stay in the gallery after both merge.

**Recommended:** Option A: it mirrors the handoffs the maintainer already chose (FR-035, FR-036), so both galleries end with the real shared parts and neither pull request waits for the other.

| Option | Description |
| --- | --- |
| A | Same rule as **Retry**: whichever of PR #188 and PR #189 merges second replaces this feature's gallery stand-ins with #123's chips, copy button and buttons |
| B | This feature only: if #123 merges first, this feature uses #123's controls before it merges; if this feature merges first, the stand-ins stay until a later issue replaces them |
| C | Neither: the gallery keeps its stand-ins; only **Retry** switches (FR-035) |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7711029482): A. Whichever of #188 and #189 merges second replaces all remaining gallery stand-ins with the real shared components, including #123's chips, **Copy** button and other buttons in facts values, card right slots and the three compositions; the same handoff as **Retry** and the reciprocal icons, cards and tiles rule. Neither pull request waits for the other. Recorded in the spec as FR-037 and SC-009.
