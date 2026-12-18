---
feature: 119-evaluation-foundation
gate: clarify
round: 5
status: open
---

# Review boundary: private int storage and Option A controls

## Q1: Purge-only access boundary

**Question:** Can the affected independent owners confirm the revised Option A controls for purge, permissions and deletion on this revision, with any required changes?

**Direction selected:** [Option A](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7814873180)
isolates mutable cleanup metadata from immutable versions and ratings
and restricts lifecycle tagging. This is not independent review or
implementation approval.

Why it matters: the existing storage module creates a deletion policy
even without an image. The v6 proposal separates that effect. Do not
request a new sign-off solely for reversible, bounded empty storage and
private networking within [VIII's limits](plan.md#routine-eligibility-and-exit-conditions).
They require ordinary maintainer approval, not a waiver. No deployment
or activation is requested.

**Recommended:** One consolidated, non-sensitive confirmation for the changed controls only.

Cover the [domain decisions](gates.md#proposed-review-boundary) for
[Option A](plan.md#option-a-independent-cleanup-without-content-authority)
and the [proof matrix](quickstart.md#provisioning-proof-matrix). Identify
each independent reviewer, domain, exact design revision, target, decision,
rationale, conditions and safe evidence reference. Reuse unaffected
evidence where verified; if scope is uncertain, repeat the affected review.
Return the decisions and references without private material. Reconcile findings, repeat
clarification and analysis and obtain explicit approval for the final design
and tasks before T062. No live authorization follows. @marvinbuss owns
later deployment after main. Resolve the #119 auto-close conflict and
align [#273](https://github.com/PerfectThymeTech/allegro/issues/273) before
merge. No qualification or model resources from #192, #193 or #252.

The [mock comparison](research.md#mock-comparison-2026-12-17) is a baseline,
not proof of the proposed seven-resource stage. A digest is not needed
for empty storage and cannot authorize consequential effects.

## Implementation round 4 evidence (unresolved, carried into Q1)

At `64eac6f0`, the mocked Terraform plans and the offline
[`purge` command regression](../../code/evaluation/tests/integration/test_startup.py)
show two distinct failures with the API down (FR-017/023):

| Operation | Current purge role | Effect of denial |
| --- | --- | --- |
| Set the restricted lifecycle tag before expiry | Blob read/delete, no `tags/write` | No lifecycle backstop for untagged objects. |
| Replace `cases:*` with structured expiry metadata under the original ETag | Records read/query/delete, no `items/replace` | Even after verified Blob removal, the old manifest retains references. Retries fail without a healthy heartbeat; the expiry audit is not duplicated. |

Adding `items/replace` on all of `evaluation-records` would also allow changes
to immutable bodies and ratings. An ETag is not an authorization boundary.
Tag changes can affect deletion of eligible objects too. Do not broaden access,
skip tagging, rely on API uptime or treat an expiry audit as proof of cleanup.

Review isolation, tag scope, migration of existing inventory, cost and
rollback without resetting clocks or losing pending deletions. Preserve append-only audit, no Blob
uploads, day-89 expiry, verified removal by day 90 and failure alerts.

The [prior request](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7801588164)
does not establish independent review of this revision.

## Implementation round 3: required storage module README (answered)

**Question:** May I create `code/infra/terraform/modules/evaluation-storage/README.md` for T048?

The [structure check](https://github.com/PerfectThymeTech/allegro/actions/runs/49955985610/job/153979611121)
requires this file in every module. The approved tasks name the storage implementation
and operations runbook but not this file. The local structure check reproduces the failure.

**Recommended:** Request the README describing the module inputs, outputs, identity-only
access, lifecycle limitations and link to the deletion runbook. Keep the check unchanged.

**Answer:** [@marvinbuss, 2026-12-17](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7801089256):
Proceed with the module README and finish T048. Preserve the structure check,
non-personal scope and retention safeguards. No live action, publication,
provisioning, activation or T033 qualification.

## Revised implementation approval (analysis pass 6, answered)

**Answer:** [@marvinbuss approved](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7789665563)
the revised design at `4136d3a7` after pass 6 (`efa33845`). Begin with
T050 refusal and purge regressions. T033 remains unpassed under #252.
This authorizes implementation only, not live actions or real-data use.

The [previous scope](https://github.com/PerfectThymeTech/allegro/tree/4136d3a73eb0466dbcb58045f40ae71eec5e0003/specs/119-evaluation-foundation)
does not authorize the proposed design or any deferral.

## Analysis pass 6

No unresolved findings, constitution conflicts, unmapped tasks or accepted
risks. All 31 active requirements and 16 success criteria have task coverage;
all 66 constrained fields have implementing citations. Checklist: 16/16.
This is design coverage, not evidence of completed implementation.

| Coverage | Implementing and verification tasks |
| --- | --- |
| Callers, datasets, judges, versions and limits (FR-001–004, FR-006–012, FR-015, FR-026–029; SC-001–003, SC-006, SC-010–011, SC-013, SC-016) | T001–T025, T050–T055 |
| Ratings, role enforcement, visibility and contract (FR-005, FR-013–014, FR-020–022, FR-030; SC-007–008, SC-017) | T002, T005, T008, T026, T034–T042, T050–T053 |
| Classification, expiry, deletion and audit (FR-016–019, FR-032; SC-004–005, SC-012, SC-015) | T006–T012, T018–T021, T026–T027, T029–T030, T032, T050–T055, T043–T048 |
| Application delivery, monitoring and documentation (FR-023–025; SC-009) | T004, T007, T009–T010, T042–T048, T051, T054–T055 |

The [canonical field inventory](data-model.md#shapes) maps asset and tombstone
fields to T008/T011, caller to T015, judge to T024, dataset to T019/T029,
case to T019/T020/T029/T030, draft to T012 and rating to T036. T053/T054
recheck effective policy and the structured projection. The [handoff](research.md#scope-and-downstream-handoff)
preserves retired IDs and the original evidence requirements for #252.

## Superseded implementation round 2

T049's offline checks at `e16341b` did not qualify the live suite.

The [maintainer decision](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7788079656)
supersedes the [prior handoff and questions](https://github.com/PerfectThymeTech/allegro/blob/c9164011956250c31f67825916481eeb94354298/specs/119-evaluation-foundation/questions.md).
T033 has **not** passed. #252 owns qualification and future activation;
neither prior approval applies to this revision.

Historical approvals: [pass 4, `53de805`](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7713516404)
and [pass 5, `6a8260f`](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7753346448).
