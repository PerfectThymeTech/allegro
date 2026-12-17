---
feature: 102-fix-release-image-tags
gate: analyze
round: 3
status: answered
---

# Analysis pass 3: publication ownership and cutover (answered)

**Design decisions only.** The four round-12 decisions in the
[clarification record](spec.md#session-2026-12-17) stand. The
[earlier approval](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7743572590)
does not cover this revision. [Round 13](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7792927333)
left all eight threads open. **Keep affected publication, retries and repairs
on hold.** The ledger does not stop either workflow. Do not use the current
rerun or direct-copy instructions as authorization. Limit recovery to
read-only inspection and escalation.

The maintainer answered both questions in [PR comment 7799683748](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7799683748).
These answers guide design revisions; they do not grant permissions or
authorize implementation, operations or merge. Independent release/registry,
CI, security/identity and Azure platform reviews remain outstanding.

## Q1: Journal ownership and publisher access

**Question:** Who should own the durable write journal, and how should protected publishers access it under FR-010? (I4, HIGH)

Why it matters: the [proposed hosted identity](plan.md#storage-and-access-proposal-for-review)
needs `id-token: write`, which the exact permissions in FR-010 and SC-004
exclude. A package token does not grant Azure access. The publisher must
not be able to clear its own uncertain write.

**Recommended:** A — Azure platform owns storage and restore; release engineering owns recovery; security reviews narrowly scoped federation. Revise FR-010 before any grant.

**Answer (@marvinbuss):** A. Azure platform owns storage and restore; release engineering owns recovery; security reviews short-lived, table-scoped federation for trusted publishing jobs only. Publishers may read and insert claims and read decisions, but cannot clear their own uncertainty. A separate maintainer appends audited decisions with independent registry-owner evidence. PRs, classification and smoke stay unprivileged.

| Option | Design consequence |
| --- | --- |
| A | Propose table-scoped access through a short-lived identity only for trusted publishing jobs. Revise FR-010, SC-004, contracts and role tests together. Allow claim reads/inserts and decision reads only. A separate maintainer appends audited decisions with independent registry-owner evidence. Keep classification, PRs and smoke unprivileged. Require dedicated platform and workflow reviews. |
| B | Keep exact FR-010 permissions. Return the access model for a separately costed isolated managed-identity runner design with the same ownership and separation of duties. Do not fall back to long-lived keys. |
| Short | Name another accountable owner and least-privilege access model. |

## Q2: Legacy writers and manual recovery

**Question:** How should the CI and release owners prevent old workflows, reruns and direct repairs from bypassing destination holds? (C1, CRITICAL)

Why it matters: the [current workflow](../../.github/workflows/images.yml)
does not enforce a protected hold, its shared wiring is still in this PR,
and the [existing runbook](../../docs/runbooks/image-publishing.md#recover-a-failed-release)
permits unguarded writes. A journal only protects participating writers.
Constitution XIII requires dedicated ownership of shared changes. Neither
option permits leaving that wiring here or resuming an unguarded writer.

**Recommended:** A — prove a fail-closed hold first, coordinate the existing YAML transfer to a dedicated CI-owner PR, and permit only guarded recovery after separate activation.

**Answer (@marvinbuss):** A. CI and release owners establish and prove a protected hold for both writers before transferring the existing workflow diff to a dedicated CI-owner PR. Proof must cover old refs, historical reruns, missing or invalid activation settings and direct manual copies. Interim recovery is read-only. Future missing-only repair requires audited clearance, fresh checks and a new exclusive claim.

| Option | Design consequence |
| --- | --- |
| A | CI and release owners first establish a protected repository/package hold for both writers. Coordinate migration of the existing workflow diff out of #196 without a gap or incompatible deployment. Restrict writers and prove old refs, historical reruns, missing/invalid activation settings and unguarded manual copies cannot write. Plan read-only interim guidance; allow a missing-only repair only after audited clearance, fresh checks and a new exclusive claim. |
| B | Keep publication disabled and design a single independently controlled write authority as the only package writer. Move shared wiring to dedicated CI work, prohibit direct repairs and reassess trust, cost and availability before approval. |
| Short | Propose an equivalent enforceable cutover with named owners and proof. |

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
