# Evaluation configuration and evidence (increment 1)

The full #192 records (release, sizing fingerprint, restart and execution
records) are deferred. They're preserved at
[`97b17a90`](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/data-model.md).

## `app_environment.synthetic_evaluation`

Optional. Absent or `null` creates nothing. All attributes are required when
the object is present. Validation rejects a missing, unknown or wrongly typed
attribute at every level before Terraform converts the value.

| Field | Type | Rule |
| --- | --- | --- |
| `names.model` | string | One lowercase DNS label, 1–63 characters (`^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$`), also the custom subdomain. Differs from `names.language` and `model.account_name`. |
| `names.language` | string | Same label rule. |
| `capacity` | number | Positive whole number of Global Standard capacity units. |
| `language_tier` | string | `S` or `S0`. |
| `evidence` | object | Five items, below. |

The environment must be `int` in `swedencentral`.

## Evidence items

Every item has four common fields:

| Field | Rule |
| --- | --- |
| `owner` | Reference of 1–39 letters, digits, `-` or `_`, starting with a letter or digit. Not a placeholder (`unknown`, `none`, `pending`, `tbd`, `catalog…`, `catalogue…`). |
| `ref` | Same rule: an opaque, non-sensitive pointer to the reviewed source. Not a URL, credential or sample content. |
| `observed` | `YYYY-MM-DD`. Not in the future and later than 31 × 24 hours before the check, so an item is valid through day 30. |
| `expiry` | `YYYY-MM-DD`. Valid through the end of that UTC day. |

Freshness is checked at plan (`plantimestamp()`) and again at apply
(`timestamp()`). `sizing.observed` must be on or after every other item's
`observed` date.

| Item | Additional fields | Rule |
| --- | --- | --- |
| `model` | `subscription_id`, `deployment`, `version`, `sku`, `rpm_per_unit`, `tpm_per_unit`, `quota_tpm` | Subscription equals `environment.subscription_id`; `gpt-6-luna`, `2026-09-22`, `GlobalStandard`. |
| `language` | `tier`, `language`, `detection_rpm`, `pii_rpm` | Tier equals `language_tier`; language `en`. |
| `network` | none | Private endpoint and managed identity support for both services, by `ref`. |
| `handling` | `processing_region`, `global_processing` | `swedencentral`; `inference-only`. Data use, monitoring, retention and deletion terms by `ref`. |
| `sizing` | `rpm`, `tpm`, `detection_rpm`, `pii_rpm` | Combined peak demand of synthetic CI and the evaluation application. |

## Capacity rules

All numeric evidence values are positive whole numbers, and:

- `capacity × model.rpm_per_unit ≥ sizing.rpm`
- `capacity × model.tpm_per_unit ≥ sizing.tpm`
- `model.quota_tpm ≥ capacity × model.tpm_per_unit`
- `language.detection_rpm ≥ sizing.detection_rpm`
- `language.pii_rpm ≥ sizing.pii_rpm`

## Resources

| Address | Purpose |
| --- | --- |
| `terraform_data.synthetic_evidence[0]` | Carries the evidence preconditions; the accounts depend on it. |
| `azurerm_cognitive_account.synthetic["model"]` | AIServices S0 account for the model. |
| `azurerm_cognitive_account.synthetic["language"]` | TextAnalytics account at the tier. |
| `azurerm_cognitive_deployment.synthetic[0]` | `gpt-6-luna` `2026-09-22`, Global Standard, `NoAutoUpgrade`. |
| `module.synthetic_endpoint["model"].azurerm_private_endpoint.this`, `module.synthetic_endpoint["language"].azurerm_private_endpoint.this` | Private endpoints in the existing subnet and DNS zones. |

Integrity: Validation and the evidence preconditions run before any evaluation resource changes, both accounts depend on the evidence record, and the existing state lock and saved plan bind what is applied to what was reviewed.

Transition: Existing state needs no migration. Absent to present adds the six addresses, present to absent deletes exactly those six, and other resources stay unchanged in both directions (`provision_on_existing_state`, `teardown_by_removal`).

These six addresses are the only exact set that the delivery may delete
without a destroy plan, all together and with no other change
([contract](contracts/evaluation.md#teardown)).
