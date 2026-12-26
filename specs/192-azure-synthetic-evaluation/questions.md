---
feature: 192-azure-synthetic-evaluation
gate: analyze
round: 14
status: answered
---

# Increment 1 analyze decisions

Earlier rounds (1–12, all answered) are preserved at
[`97b17a90`](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/questions.md).
Clarify found nothing left to ask after
[Session 2026-12-22](spec.md#session-2026-12-22).

## Answered Q1: Delivery deletion exception for teardown

**Question:** Q3 A (ordinary reviewed teardown) can't work on `main`
alone. `terraform_delivery.plan_changes` blocks every deletion outside a
destroy plan, and a destroy plan removes the whole environment. FR-025
therefore adds a narrow exception. A pure deletion of the six evaluation
addresses passes. Any other deletion, a replacement of an evaluation
resource, or a plan that mixes the two is still blocked. Accept this
exception?

| Option | Effect |
| --- | --- |
| A | Accept the narrow exception (T108–T109) with tests for the allowed and blocked cases. |
| B | No delivery change. Teardown needs a separately reviewed manual operation outside the delivery. |

**Recommended:** A. It is the smallest change that makes Q3 A usable, and
every other deletion stays blocked.

**Answer:** @marvinbuss chose A on 2026-12-22
([comment](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7931007308)),
limited to the exact evaluation-only deletion plan: the five dedicated Azure
resources and the evidence record, with no mixed changes, replacements or
other deletions.

## Answered Q2: Evidence-rule test coverage

**Question:** Pass 13 found that SC-002 requires a test for each US2 rule,
but T106 had none for the model, version and SKU, the Language tier and
language, the processing region or a placeholder owner. T106 now adds
`reject_placeholder_owner`, `reject_other_model_evidence`,
`reject_other_language_evidence` and `reject_other_region`. Accept this
remediation?

| Option | Effect |
| --- | --- |
| A | Accept the expanded T106. |
| B | Name other coverage. |

**Recommended:** A. Each rule then has one failing case.

**Answer:** @marvinbuss chose A on 2026-12-22, as compact offline Terraform
cases in the existing test setup, with no separate test system or live runs.

## Answered Q8: Implementation approval

**Question:** Do you approve the spec, plan, and tasks at `9a7e0140` for implementation? Approving also confirms (1) that the three domain design reviews (Azure platform and identity; Terraform delivery and networking; evaluation and privacy) stay deferred until before the first apply; and (2) these agent decisions: Q6: add T113 to cover the published closed-schema fix (it had no task); Q7: a partly created set of services can't use the teardown exception, so finish the apply first or make a separate reviewed change (this keeps the exact six-address guard).

[Design at `9a7e0140`](https://github.com/PerfectThymeTech/allegro/tree/9a7e01405868633e86956b721c6afd6a2bad9267/specs/192-azure-synthetic-evaluation).

Why it matters: the earlier approvals no longer count after the upgrade. All
13 tasks are already done, so approval starts only a check of the finished work
and a new converge pass. It authorizes no Azure access, plan or apply.

What changed since the 2026-12-22 approval:

- FR-001 and US1 scenario 6 now say that missing, unknown and wrongly typed
  settings are rejected. You decided this on 2026-12-21.
- FR-025 and US3 scenario 3 now name partial and mixed teardowns as blocked,
  as in your 2026-12-22 answer to Q1.
- The spec has the scope record and the plan has its evidence section.

**Recommended:** A. The scope is the one you approved on 2026-12-22, nothing is enabled, and the analyze pass has no open finding.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**Answer:** A on 2026-12-26, posted from @marvinbuss's account
([comment](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-8080998304)).
It approves the spec, plan and tasks at `9a7e0140`, including Q6 and Q7.
Copilot decided this under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
to apply recommended options. It isn't a new personal review by him.

The three domain design reviews stay deferred until before the first apply.
That isn't a new decision either: @marvinbuss deferred them himself on
[2026-12-17](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7810330656)
and 2026-12-18 (live session, recorded in [the ledger](gates.md#history)).
This answer only renews the deferrals for the smaller scope. It authorizes no
Azure access, plan, apply, activation or merge.
