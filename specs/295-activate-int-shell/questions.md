---
feature: 295-activate-int-shell
gate: analyze
round: 1
status: answered
---

# Implementation approval — #295

Review the [specification](spec.md), [compact plan](plan.md) and [five tasks](tasks.md)
at [ebec4ae](https://github.com/PerfectThymeTech/allegro/commit/ebec4aeb7f2a2185418e392d8151981c07efbdd9).
The [two clarification answers](spec.md#clarifications) did not grant approval.

## Q1: Approval to implement

**Question:** Do you approve the spec, plan, and tasks for implementation?

Why it matters: Approval starts implementation automatically. It does not
authorize merge, deployment or activation.

One label-free image will serve only the selected frontend and matching routes.
Legacy remains the default. Synthetic tests must prove isolation, access checks,
privacy, rejection of mixed releases and rollback. No reviews are deferred.
The [owner handoff](contracts/release.md#handoff) is required before merge;
the audience and rollout need separate authorization.

| Option | Description |
| --- | --- |
| A | Approve: start implementation. |
| B | Request changes: describe the revision needed. |

**Answer:** [@marvinbuss approved option A](https://github.com/PerfectThymeTech/allegro/pull/296#issuecomment-7897353993)
for the spec, compact plan and T001–T005 at `ebec4ae`. Implementation only.
Keep [rollout and verification #297](https://github.com/PerfectThymeTech/allegro/issues/297)
open. No live work, access changes, deployment, activation or merge.
