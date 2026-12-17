---
feature: 102-fix-release-image-tags
gate: analyze
round: 4
status: superseded
---

# Approval to implement

Analysis passed after four passes. The four round-12 decisions and Q1/Q2
answers are recorded in [spec.md](spec.md#clarifications). The previous
approval does not cover this revision. **Keep publication, retries, repairs
and other writes on hold.** The ledger does not stop either workflow; interim
recovery remains read-only inspection and escalation.

The maintainer answered Q1/Q2 in [PR comment 7799683748](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7799683748).
Those design decisions do not grant permissions or authorize operations.

**Question:** Do you approve the revised specification, plan and tasks for implementation? (approval)

Why it matters: implementation approval is a separate human gate. The plan
requires independent domain reviews before approval, and approval does not
authorize publication, activation, deployment or merge.

**Recommended:** Option B — defer implementation approval until all required
independent reviews and protected-hold evidence are recorded.

| Option | Description |
| --- | --- |
| A | Approve only after linking independent release/registry, CI, security/identity and Azure platform reviews, plus CI/release proof that the protected hold blocks both writers, old refs, historical reruns, missing/invalid activation settings and direct manual copies. |
| B | Request changes or defer approval until the required reviews and hold proof are available. |

Once the reviews and hold evidence are linked, answer in one PR comment that
starts with `@copilot` and explicitly says `approve` or `request changes`.
Approval authorizes only the implementation gate, not any live operation.

## Disposition and coverage

| Round 13 item | Disposition, not a resolution |
| --- | --- |
| [Signal cleanup](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955128051) | Direction settled: FR-014, T039/T041. Implementation and surviving-child evidence pending. |
| [Content proof](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955216628) | Direction settled: FR-015, T040/T042. Bounded config, encoding and DiffID evidence pending. |
| [Actual export](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955216633) | Direction settled: FR-016, T047. Existing Linux lane only; real isolated round trip and CI-owner review pending. |
| [Late writes](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4955216642) | Durable claims and audited recovery are required, not optional. FR-017–018, T043–T046. Q1 covers ownership and access, Q2 covers enforcement. |
| [Protected hold](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4956118606), [shared workflow](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4956118650), [manual recovery](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4956118688) | Consolidated in Q2, T038/T045–T046. No hold, transfer or runbook change implemented. Rejecting or waiving the shared-asset rule is not an option. |
| [Reservation order](https://github.com/PerfectThymeTech/allegro/pull/196#discussion_r4956118717) | [Transition 2](data-model.md#transitions) now states the existing FR-017 and T045 invariant: eligible → reserving → ready only after both acknowledgements. Partial or uncertain reservation blocks both writes. Documentation only; thread remains open. |

| Requirement group | Task coverage |
| --- | --- |
| FR-001–004, SC-001–003 | T001, T004–008, T010–016, T018–019, T028–029, T033, T043–047 |
| FR-005–010, SC-004, FR-019, SC-007 | T002–010, T012–013, T017–037, T038–048; Q1/Q2 design directions recorded, hold proof and independent reviews pending |
| FR-011–013 | T004–009, T018, T020–029, T032–035, T039–046 |
| FR-014–016, SC-006 | T039–042, T047–048 |
| FR-017–018, SC-005 | T038, T043–046, T048 |

All 19 requirements and seven success criteria have task coverage, not proof
of implementation. The 19 original fields in [the model](data-model.md)
map to T006–008, T012 and T015; the seven persistent fields map to T044,
with T041/T045 covering revised outcomes and readiness. 17 scenarios,
48 tasks (37 prior, 11 pending), no unmapped tasks or accepted risks.
The design directions for one critical ownership/cutover issue and one high
access inconsistency are recorded. Protected-hold proof, access qualification,
four independent reviews and renewed implementation approval remain
outstanding; neither finding is accepted as risk.

**Next:** obtain independent release/registry, CI, security/identity and Azure
platform reviews of this revision. Record approvers and evidence, then seek
renewed implementation approval as a separate decision. Stop before T038.
