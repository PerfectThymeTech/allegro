# Evaluation services contract (increment 1)

The full #192 dispatch, run-control and result contract is deferred. It's
preserved at
[`97b17a90`](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/contracts/evaluation.md).

Compatibility: Additive. The input is optional and the output is `null` without it, so existing configurations, plans and output consumers keep working. In the delivery, only the exact six-address deletion is newly accepted.

## Output `evaluation_services`

`null` when `app_environment.synthetic_evaluation` is absent. Otherwise:

| Key | Value |
| --- | --- |
| `model_account_id` | Resource ID of the model account. |
| `model_endpoint` | `https://<names.model>.openai.azure.com`. |
| `deployment` | `gpt-6-luna`. |
| `model_version` | `2026-09-22`. |
| `language_account_id` | Resource ID of the Language account. |
| `language_endpoint` | `https://<names.language>.cognitiveservices.azure.com`. |

The values identify resources only; they contain no key or secret.
`environment_manifest.private_endpoints` also lists both private endpoint
IDs, so `check_environment.py` verifies their approval after an apply.

A consumer (#252) adds its own managed identity and role assignments
scoped to these account IDs, in its own reviewed change. This increment
grants no access.

## Plan and apply

The existing delivery plans and applies the change
([Terraform delivery](../../../docs/runbooks/terraform-delivery.md)). Before
any evaluation resource, the evidence preconditions run at plan time and
again when the saved plan is applied. A failure stops the run with
Terraform's error and creates nothing.

## Teardown

Removing the object plans a pure `delete` of each of the six addresses
listed in the [data model](../data-model.md#resources).
`terraform_delivery.plan_changes` accepts that plan without `destroy` only
when all six are deleted and every other resource change is `no-op` or
`read`. It keeps raising `terraform_destructive_plan_blocked` for:

- a deletion of only some of the six;
- a replacement of an evaluation resource, for example after a name change;
- any create, update or other deletion in the same plan;
- any other deletion.

The plan is reviewed and applied like any other.
