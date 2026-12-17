---
feature: 102-fix-release-image-tags
gate: analyze
round: 5
status: open
---

# Analysis pass 5: one scope decision

Review the [parent boundary and design at 78262508](https://github.com/PerfectThymeTech/allegro/blob/78262508bbd077fccac39e0f4c23193c4d8f2f15/specs/102-fix-release-image-tags/plan.md#proposed-independent-increment)
and [child handoff](tasks.md#separate-child-proposal--not-executable-on-196).
The [earlier Q1/Q2 answers](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7799683748)
stand. This is **not** a request to approve implementation on #196.

## Q1: Separate the offline replay

**Question:** Accept only the O1–O3 boundary for a separate release-tooling child of #102 from clean main, keeping #196 on hold? (X1, CRITICAL)

Why it matters: [the actual callers](research.md#inactive-boundary) rule
out the disabled-increment exception on #196 (Constitution X and XIII).
The existing workflow and direct repair can write. Even merging or
reverting tests on `main` can trigger publication. No hold is proved.

**Recommended:** Option A: isolate the two-attempt replay in a new test module with its own issue, PR, ledger and human approval. Keep the protected hold as a prerequisite to merge, not to modeling.

| Option | Description |
| --- | --- |
| A | Accept the split at `78262508` and have release tooling prepare only the child design and tasks. Require fresh child approval before code. |
| B | Park the child. Keep all work on hold pending the parent reviews and protected-hold evidence. |

Reply on [#196](https://github.com/PerfectThymeTech/allegro/pull/196)
with `@copilot Q1: A — pass 5, 78262508, split only` or `@copilot Q1: B — pass 5, park`.
Neither answer approves implementation, defers reviews, transfers wiring,
grants access, authorizes publication or permits a merge. Recovery stays
read-only. Do not start T038.

## Disposition and coverage

| Round 13 item | Disposition, not a resolution |
| --- | --- |
| [Signal cleanup](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955128051) | Direction settled: FR-014, T039/T041. Implementation and surviving-child evidence pending. |
| [Content proof](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955216628) | Direction settled: FR-015, T040/T042. Bounded config, encoding and DiffID evidence pending. |
| [Actual export](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955216633) | Direction settled: FR-016, T047. Existing Linux lane only; real isolated round trip and CI-owner review pending. |
| [Late writes](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955216642) | Durable claims and audited recovery are required, not optional. FR-017–018, T043–T046. Q1 covers ownership and access, Q2 covers enforcement. |
| [Protected hold](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4956118606), [shared workflow](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4956118650), [manual recovery](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4956118688) | Consolidated in Q2, T038/T045–T046. No hold, transfer or runbook change implemented. Rejecting or waiving the shared-asset rule is not an option. |
| [Reservation order](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4956118717) | Round 14 verified the already resolved documentation item: [transition 2](data-model.md#transitions) requires eligible → reserving → ready only after both acknowledgements. Partial or uncertain reservation blocks both writes. Not proof of implementation. |

| Requirement group | Task coverage |
| --- | --- |
| FR-001–004, SC-001–003 | T001, T004–008, T010–016, T018–019, T028–029, T033, T043–047 |
| FR-005–010, SC-004, FR-019, SC-007 | T002–010, T012–013, T017–037, T038–048; prior Q1/Q2 decisions recorded, hold proof and independent reviews pending |
| FR-011–013 | T004–009, T018, T020–029, T032–035, T039–046 |
| FR-014–016, SC-006 | T039–042, T047–048 |
| FR-017–018, SC-005 | T038, T043–046, T048 |

All 19 requirements and seven success criteria have task coverage, not proof
of implementation. The 19 original fields in [the model](data-model.md)
map to T006–008, T012 and T015; the seven persistent fields map to T044,
with T041/T045 covering revised outcomes and readiness. 17 scenarios,
48 tasks (37 prior, 11 pending), no unmapped tasks or accepted risks.
O1/O2 map to the first child push and O3 to the second. No parent task
is fulfilled by the example. Pass 5 found one critical boundary decision,
no duplicate or ambiguous requirements and no additional field or task
gaps. Protected-hold evidence, independent release/registry, CI,
security/identity and Azure platform reviews and renewed parent approval
are outstanding. The seven remaining threads are not resolved by this plan.
