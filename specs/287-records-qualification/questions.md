---
feature: 287-records-qualification
gate: clarify
round: 1
status: open
---

# Open question: clarify round 1 after the rewrite

The [four earlier questions](https://github.com/PerfectThymeTech/allegro/blob/2d8fabba08a17df775d348e2064697ee5fd4522f/specs/287-records-qualification/questions.md)
were superseded, not answered. Only the visual decision below is open.

## Q1: One short runbook flow

**Question:** Should the runbook diagram branch by action so readers can see at a glance that merging leaves recording off and activation needs a separate decision? (FR-010)

Why it matters: A successful merge must not look like permission to enable recording.

**Recommended:** Option A - Start with “Merge or activate?” and split into two paths. End the merge path at “Still off”; show verification before human authorization on the activation path.

| Option | Layout for one diagram |
| --- | --- |
| A | Branch from the action to inactive merge proof or exact-candidate verification followed by authorization for the environment and audience. Route failures to a shared stop and recovery step. |
| B | Stack two independent rows, merge above activation. Show each row's evidence, decision and recovery beside its outcome, with no arrow from merge to activation. |

Reply on [PR #291](https://github.com/PerfectThymeTech/allegro/pull/291)
with `@copilot Q1: A` (recommended), `@copilot Q1: B` or a short alternative.
This confirms the diagram only, not implementation or activation.
