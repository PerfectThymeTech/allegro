---
feature: 127-app-shell-v2
gate: analyze
round: 1
status: answered
---

# Implementation approval

**Answer: A.** [@marvinbuss approved](https://github.com/PerfectThymeTech/allegro/pull/282#issuecomment-7850345907)
the spec, plan and T001–T012 at `4a5ef87` for isolated implementation and
testing only. Keep the existing shell active and the integration tenant label
unset. No deployment, activation or merge.

## Q1: Approve the inactive five-page shell

**Question:** Do you approve the spec, plan, and tasks for implementation?

Why it matters: Approval starts implementation, not deployment or activation.

**Recommended:** Option A - Build and test the signed-in shell on an isolated host. Keep the shipped release on the current shell and the integration tenant name unset.

Review the [spec](spec.md), [plan](plan.md), [contract](contracts/shell.md)
and [tasks](tasks.md) at [4a5ef87](https://github.com/PerfectThymeTech/allegro/tree/4a5ef873c3d22fed92c85704170a33babff69668/specs/127-app-shell-v2).
The change preserves page content and permissions. It covers legacy bookmarks,
session privacy, role enforcement, account navigation, both themes, accessible
responsive layouts and rollback. Keep the environment and current page visible;
hide the tenant first. No live badges, page redesign or new privileges.

The environment owner supplies the reviewed tenant name in a separate
activation change. The shell owner checks visual fit in `int` after activation
and before release. No required merge checks or independent reviews are deferred.

| Option | Description |
| --- | --- |
| A | Approve: start implementation within these bounds. |
| B | Request changes: describe the change before implementation. |
