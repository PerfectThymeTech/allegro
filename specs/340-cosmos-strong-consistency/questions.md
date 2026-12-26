---
feature: 340-cosmos-strong-consistency
gate: analyze
round: 3
status: answered
---

# Answered question: approval to implement, again

The design you approved in Q5 is unchanged, but the approval no longer counts.
Once it was recorded, the gate check reported `missing evidence: plan`, the known
[agentic-engineering#323](https://github.com/PerfectThymeTech/agentic-engineering/issues/323)
bug. The fix is one phrase in the plan's `Evidence:` line, and any plan change
needed a new approval.

This covers the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) at revision
[df71fe6](https://github.com/PerfectThymeTech/allegro/commit/df71fe6). Since 1338459
only the reason in that line changed, to `Previously approved full design`.
A third analysis pass found nothing.

To answer, add a pull request comment: `@copilot approve`. To ask for changes,
write `@copilot Q6: B, <what to change>`.

## Q6: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? Only the reason in the plan's `Evidence:` line changed since Q5. Approving also confirms these agent decisions again: Q2: run the recording tests with `ci.py test`; Q3: show the first failing test with `terraform test` in the module; Q4: the Terraform failure message says that the applications request Strong reads.

Why it matters: implementation can't start without it.

**Recommended:** Option A: The scope, requirements and tasks are the ones approved in Q5.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**Answer:** A, [comment from @marvinbuss's account](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083811976), for the design at df71fe6 including Q2, Q3 and Q4. Decided by Copilot under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) to apply recommended options; not a personal review by him. It authorizes no merge and no Azure access.

## Earlier approval

**Q5: A**, for 1338459, by [comment from @marvinbuss's account](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083565556).
Decided by Copilot under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
not a personal review by him. It authorized no merge and no Azure access.
