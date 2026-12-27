---
feature: 460-model-judge-gate
gate: analyze
round: 1
status: open
---

# Implementation approval

## Q1: Implementation approval

**Question:** Do you approve the spec, plan, and tasks at `0fe4b5ec` for implementation? Approving also confirms these agent decisions: the chip "Not checked against people" stands next to **Gate**, in the list and at the top of the judge, only while such a judge can block; nothing is built for copying a judge, because the console has no such action; the plan needs no diagram.

**Recommended:** A, approve. The issue settles the behavior, and the change reuses the page's existing switch, chips and dialog.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `0fe4b5ec`.

Why it matters: implementation starts once you approve. One effect goes beyond
the Judges page: a new simulated caller starts with every judge that can block
and fits it, as spec 140 decided. From now on that includes judges that use a
model, once an editor lets them block. Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q1: A` on the pull request. |
| B | Request changes: comment `@copilot Q1: B` and describe them, or name the agent decision to overturn. |

**Answer:**
