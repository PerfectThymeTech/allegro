---
feature: 104-fix-images-running-check
gate: analyze
round: 1
status: open
---

# Open questions: analysis pass 1

Reply on PR #195 with `@copilot Q1: A` or `@copilot Q1: B`, or answer in
a live session. This resolves the finding, not approval to implement.
Both clarification rounds are recorded in [the spec](spec.md#clarifications).

## Q1: Evidence for single-revision traffic (FR-003, FR-005, SC-002)

**Question:** When should we verify that Azure reports the serving revision’s traffic weight in the single-revision mode both apps use? (C1, HIGH)

Why it matters: the [plan](plan.md#design) selects all positive-weight
revisions. Azure documents the field but not its presence in this mode
([research](research.md#which-revisions-receive-traffic)). T002 and T015
use synthetic responses only. If the field is absent, a correct deployment
could fail. Neither the newest revision nor activity alone proves traffic.

**Recommended:** Option A: validate the assumption once against an existing
app before implementing the selector. No deployment or recurring portal
inspection is needed.

| Option | Description |
| --- | --- |
| A | Add a prerequisite to the validation guide and tasks before T010. Have an authorized maintainer confirm the `2024-03-01` revision list shape from an existing single-mode app. Record only whether serving and historical weights are present and their values, then model that shape in fake tests. If inconclusive, stop and revise the design before proceeding. |
| B | Add a one-time read-only compatibility check to the validation guide and final verification task T015 instead. Implement against the documented shape, still fail closed, and require the same maintainer evidence before merge. If the shape differs, revise and retest before merge. |
| Short | Your own resolution (10 words or fewer). |

Do not paste raw Azure responses, settings or credentials. Both options
preserve split-traffic checks and remove the manual post-deployment check.
