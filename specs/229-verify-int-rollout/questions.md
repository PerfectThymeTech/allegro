---
feature: 229-verify-int-rollout
gate: clarify
round: 1
status: answered
---

# Answered question: clarify round 1 after the offline rewrite

The [four original questions](https://github.com/PerfectThymeTech/allegro/blob/22321a8ac46474a77d8c02f87c41f1907bd178d5/specs/229-verify-int-rollout/questions.md)
were superseded, not answered.

## Q1: Offline report layout

**Question:** How should the offline report show which revision differs from the reviewed image while keeping any later deployment failure visible at a glance? (FR-005)

Why it matters: A reviewer should spot a stale recipient even at 1% traffic and never mistake matching images for a successful deployment.

**Recommended:** Option A - Lead with the synthetic outcome, any later failure, candidate, run and time. Group a comparison table by app with one row per recipient so even a small traffic split is visible.

| Option | Description |
| --- | --- |
| A | Under the headline, show expected and serving images side by side with each safe revision label, traffic share, activity and health. |
| B | Under the same headline, give each app its own section with the expected image first and stacked recipient entries for the observed image, safe label, traffic share, activity and health. |

Both layouts end with history, skipped probes, stable reason codes and next steps, in that order.

**Answer:** [Q1: A](https://github.com/PerfectThymeTech/allegro/pull/292#issuecomment-7896975446)
on 2026-12-20. This confirms the layout in FR-005 only, not implementation.
