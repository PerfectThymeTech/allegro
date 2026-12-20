---
feature: 229-verify-int-rollout
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1 after the offline rewrite

The [four original questions](https://github.com/PerfectThymeTech/allegro/blob/22321a8ac46474a77d8c02f87c41f1907bd178d5/specs/229-verify-int-rollout/questions.md)
were superseded, not answered. Only the question below is active.

## Q1: Offline report layout

**Question:** How should the offline report show which revision differs from the reviewed image while keeping any later deployment failure visible at a glance? (FR-005)

Why it matters: A reviewer should spot a stale recipient even at 1% traffic and never mistake matching images for a successful deployment.

**Recommended:** Option A - Lead with the synthetic outcome, any later failure, candidate, run and time. Group a comparison table by app with one row per recipient so even a small traffic split is visible.

| Option | Description |
| --- | --- |
| A | Under the headline, show expected and serving images side by side with each safe revision label, traffic share, activity and health. |
| B | Under the same headline, give each app its own section with the expected image first and stacked recipient entries for the observed image, safe label, traffic share, activity and health. |

Both layouts end with history, skipped probes, stable reason codes and next steps, in that order.

Reply on [PR #292](https://github.com/PerfectThymeTech/allegro/pull/292) with
`@copilot Q1: A` (recommended) or `@copilot Q1: B`. This confirms layout only, not implementation.
