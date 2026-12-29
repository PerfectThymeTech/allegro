---
feature: 500-records-off-state
gate: analyze
round: 1
status: answered
---

# Implementation approval

## Q1: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `f16f239` for implementation? Approving also confirms these choices that the issue doesn't name: the Overview shows one card, "Conversation figures aren't set up here", in place of all cards that need records, and hides the time range (visual); both pages add "This environment doesn't record conversations. Ask the people who run it."; the Overview gets its cards back by itself within about a minute after records are switched on, while Conversations reads again when it is opened; the published contract of the record reads becomes 1.2.0; the error with **Retry** that specs 147 (FR-005) and 148 (FR-008) ask for no longer applies when records are off; a console without any connection to a runtime keeps today's errors.

**Recommended:** A, approve. The change follows the issue, takes three tasks, and adds no setting, route or stored field. An older console and an older runtime keep working.

Review the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at `f16f239`, or only the
[decisions](research.md) and the [new answer](contracts/records-off.md).

Why it matters: implementation starts once you approve.

Approval doesn't authorize a merge.

| Option | Description |
| --- | --- |
| A | Approve: comment `@copilot Q1: A` on the pull request. |
| B | Request changes: comment `@copilot Q1: B` and describe them. |

**Answer:** [A, approved](https://github.com/PerfectThymeTech/allegro/pull/526#issuecomment-8168530640)
on 2026-12-29 for the spec, plan and tasks at `f16f239`, with the choices above.
Copilot decided this under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
and posted it from his account. It isn't a personal decision by him, and it doesn't
authorize a merge.
