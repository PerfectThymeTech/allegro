---
feature: 119-evaluation-foundation
gate: implement
round: 1
status: open
---

# Implementation: protected evaluation prerequisite

## Q1: T033 prerequisite

**Question:** Which merged PR provides the isolated protected VNet runner
and synthetic model environment, and where are its pre-deployment FR-023
evidence, recalculated sizing and reviewed-revision controls recorded?

T026–T032 passed offline with synthetic doubles. No qualifying merged PR
or evidence references were found at `9a8c1f7`. The separate prerequisite
must establish [provider eligibility, capacity, private access and handling](research.md#evidence-by-decision-point)
and [sizing](research.md#sizing-by-model) **before provisioning**. It must
allow only reviewed revisions to run. Luna availability is not this evidence.
No live evaluation, deployment or real-data ingestion is authorized here.

Once available, reply on PR #183 with
`@copilot Q1: proceed — <merged PR>, <dated evidence and sizing references>, <reviewed-revision control>`
using non-sensitive references only. Until verified, T033 stays open.

## Prior approval: analysis pass 4

[Pass 3 decisions](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7711910395)
Q1 B and Q2 A are recorded in [clarifications](spec.md#clarifications).
Pass 4 found no unresolved findings. No risks were accepted. All 16
[checklist items](checklists/requirements.md) pass.

- **C1:** Luna availability alone is confirmed. FR-023 blocks every deployment,
  including protected CI, pending [owner evidence](research.md#evidence-by-decision-point)
  and sizing recomputed from verified capacity.
- **U2:** The [contract](contracts/evaluation.md#case-inputs) now specifies
  independent UTF-8 byte limits for case names and expected results at draft
  write and publication, in addition to the full conversation allowance.

### Implementation approval (answered)

**Question:** Do you approve the spec, plan, and tasks for implementation?

Why it matters: approval starts implementation at T001. It does not authorize
provisioning, deployment, processing real data or release.

| Option | Description |
| --- | --- |
| A | Approve the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) and start implementation. |
| B | Request changes and describe them. |

**Answer:** A. [@marvinbuss approved implementation](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7713516404)
on 2026-12-14 against `53de805`. The deployment restrictions remain in force.
