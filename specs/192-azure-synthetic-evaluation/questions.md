---
feature: 192-azure-synthetic-evaluation
gate: analyze
round: 13
status: answered
---

# Increment 1 analyze decisions

Earlier rounds (1–12, all answered) are preserved at
[`97b17a90`](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/questions.md).
Clarify found nothing left to ask after
[Session 2026-12-22](spec.md#session-2026-12-22).

## Q1: Delivery deletion exception for teardown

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

## Q2: Evidence-rule test coverage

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
