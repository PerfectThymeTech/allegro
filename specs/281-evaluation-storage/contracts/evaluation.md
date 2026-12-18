# Empty storage configuration contract

There is no runtime or HTTP contract in this increment. The
[previous API proposal](https://github.com/PerfectThymeTech/allegro/blob/5d3a3e59bc3b3c46b9487f6f2db550c265f70fed/specs/119-evaluation-foundation/contracts/evaluation.md)
is historical input for #119 and #273, not an enabled route.

| Input | Required behavior |
| --- | --- |
| `app_environment.evaluation` | Optional, absent or null means off. Only the checked-in `int` selection is allowed in this increment. No enabling default in shared modules. |
| `app_environment.evaluation.storage_account` | Sole permitted key when selected. Required string matching `^[a-z0-9]{3,24}$`, distinct from the state account and other configured storage accounts. Retain `callerintevaluation` in Sweden Central. Availability is not assumed. |
| `data-store` module `evaluation_storage` | Internal boolean, default false, set only from a validated selection. Never widen the original five-container role allowlist. |

Validate raw input with the repository validator and enforce the same
storage-only boundary in Terraform. Reject unknown keys, malformed names,
wrong types, name collisions, unsupported regions and stale workload
settings (including `name`, `key_id`, `catalogue`, `image_digest` and
`bind_management`). Do not silently discard such keys through object
conversion. Use existing safe setting-path diagnostics without values.
The tracked selection belongs in the environment file, not a Terraform
stage-name conditional. No secret, grant, digest or model input is needed.

Only the selected endpoint ID joins `environment_manifest.private_endpoints`.
Do not change other keys, ordering of existing endpoints, application
settings, fingerprints, vault references or exposed identities. No
container access output, SAS, credential or payload. Preserve independent
#193 settings without interpreting them as evaluation inputs.
