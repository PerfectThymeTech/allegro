# Empty storage footprint

No application records, content, example data or application schema are
created. Only the following additions are permitted relative to main,
at the existing application root. Names identify Terraform addresses,
not live IDs. No default expiry, TTL, purge or tag-based deletion policy.

| Address | Invariant |
| --- | --- |
| `module.evaluation_storage[0].azapi_resource.account` | New private regional StorageV2, Standard_LRS, TLS 1.2+, HTTPS only, public network, anonymous, shared-key and cross-tenant replication disabled |
| `module.evaluation_storage[0].azapi_update_resource.blobs` | Blob service for this new empty account only; no automatic expiry, recovery changes to existing resources or application writes |
| `module.evaluation_storage[0].azapi_resource.container` | One empty private `evaluation` container; no read, write, delete or tag grants |
| `module.evaluation_endpoint[0].azurerm_private_endpoint.this` | Blob endpoint in existing private endpoint subnet with zone group pointing to existing Blob zone; no separate zone or network |
| `module.data_store.azurerm_cosmosdb_sql_container.this["evaluation-control"]` | Empty, partition `/organizationId` |
| `module.data_store.azurerm_cosmosdb_sql_container.this["evaluation-records"]` | Empty, partition `/bucket` |
| `module.data_store.azurerm_cosmosdb_sql_container.this["evaluation-audit"]` | Empty, partition `/dayBucket`; no writer or audit data |

Canonical configuration fields: `app_environment.evaluation` is optional
and off when absent or null. `evaluation.storage_account` is its only
field, a required lowercase alphanumeric string of length 3–24 when
selected; it must be distinct from existing storage names. The internal
`data-store.evaluation_storage` boolean defaults to false.
`environment_manifest.private_endpoints` preserves all existing entries
and appends the single selected endpoint ID. See the [input contract](contracts/evaluation.md).
The three new Cosmos keys are not in the grant allowlist. The five existing
keys, partition paths, TTLs, backup policy, roles and scoped principals stay
unchanged. Do not turn on item TTL with `-1` for the new containers.

Unselected → selected describes a proposed additive change, not automatic
deployment. Once applied, retention of existing resources is mandatory
until safe cleanup is independently established. Unexpected contents,
references or responsibilities stop routine handling. No transition from
empty to data-bearing is part of this design.

The [former record model](https://github.com/PerfectThymeTech/allegro/blob/5d3a3e59bc3b3c46b9487f6f2db550c265f70fed/specs/119-evaluation-foundation/data-model.md)
remains evidence for #119 and #273, not part of this increment.
