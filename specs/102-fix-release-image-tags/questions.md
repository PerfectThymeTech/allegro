---
feature: 102-fix-release-image-tags
gate: analyze
round: 6
status: answered
---

# Analysis pass 6: parent evidence under Constitution 6.0.0

## Q1: Protected hold evidence

**Question:** Where is the independent CI and release evidence for the protected hold on both image writers, or who owns the missing proof? (X1, CRITICAL; FR-019, SC-007)

Why it matters: [routine distribution](research.md#parent-reassessment-under-constitution-600)
is not activation. It still requires verified controls and respect for
existing holds. The parent changes active writers and recovery paths.
The [post-merge review](https://github.com/PerfectThymeTech/allegro/pull/196#pullrequestreview-6402936734)
does not establish a protected hold.

**Answer:** On 2026-12-18, [@marvinbuss confirmed](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7826881672)
that they will coordinate both CI and release evidence for
[b45ffa73](https://github.com/PerfectThymeTech/allegro/commit/b45ffa73be6ad5d6a859e93b015f9ec4aae9f543).
This answers ownership only. No hold has been proven or lifted.

**Independent evidence pending:** Verify denial for both writers and both
packages, including old refs, historical reruns, absent or invalid activation
settings and direct manual copies. X1 remains blocking, not an accepted
risk. All seven findings remain open. No implementation, workflow transfer,
publication, retry, repair, live operation or merge is authorized.

The [four reviews](plan.md#independent-reviews-and-current-status) remain
pending. Analysis is blocked, not waived. No new requirement or task was
added; T038–T048 remain on hold. Recovery is read-only.

## Pass 5 decision: standalone replay parked

**Answer: B — park.** On 2026-12-17 [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7810330740)
answered pass 5 Q1 at [f3a58fcb](https://github.com/PerfectThymeTech/allegro/commit/f3a58fcb0b8d5bba04de82c2a8a3671ae6d6e6f0).
The [proposal at 78262508](https://github.com/PerfectThymeTech/allegro/blob/78262508bbd077fccac39e0f4c23193c4d8f2f15/specs/102-fix-release-image-tags/plan.md#proposed-independent-increment)
and [child handoff](tasks.md#separate-child-proposal--not-executable-on-196)
are historical only. Do not create a child issue or start implementation.
The [earlier Q1/Q2 answers](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7799683748)
stand. This is **not** a request to approve implementation on #196.

### Pass 5 Q1: Separate the offline replay

**Question:** Accept only the O1–O3 boundary for a separate release-tooling child of #102 from clean main, keeping #196 on hold? (X1, CRITICAL)

Why it matters: [the actual callers](research.md#inactive-boundary) rule
out the disabled-increment exception on #196 (Constitution X and XIII).
The existing workflow and direct repair can write. Even merging or
reverting tests on `main` can trigger publication. No hold is proved.

| Option | Description |
| --- | --- |
| A | Accept the split at `78262508` and have release tooling prepare only the child design and tasks. Require fresh child approval before code. |
| B | Park the child. Keep all work on hold pending the parent reviews and protected-hold evidence. |

**Pending:** Pass 5 Q1 is answered, but X1 remains blocking, not an accepted
risk. Analysis stays in progress awaiting the required independent reviews
and protected-hold evidence. Keep #102 and T038–T048 on hold. All seven
findings remain open. Interim recovery is read-only. No review deferral,
workflow transfer, access change, publication, retry, repair, live operation
or merge is authorized.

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
O1–O3 are parked and fulfill no parent task. Pass 5 found one critical boundary decision,
no duplicate or ambiguous requirements and no additional field or task
gaps. Protected-hold evidence, independent release/registry, CI,
security/identity and Azure platform reviews and renewed parent approval
are outstanding. The seven remaining threads are not resolved by this plan.
