# evaluation-storage

Creates a new regional `Standard_LRS` StorageV2 account, its Blob service and one
empty private `evaluation` container through the management plane. No data access
is needed. The module is not for importing or modifying existing storage.

## Inputs

See [variables.tf](variables.tf): `name` must be globally unique, `resource_group_id`
and `location` identify the application group and region, and `tags` defaults to `{}`.

## Outputs

Only the account `id` for the [root's private Blob endpoint](../../app_environment/evaluation.tf).

## Behavior and failure

No lifecycle policy, versions, change feed, soft delete or point-in-time restore.
On failure retain private resources and follow the [storage runbook](../../../../../docs/runbooks/evaluation.md).

## Security assumptions

Azure encrypts storage at rest. Require HTTPS and TLS 1.2 or later. Public network
access, anonymous reads, shared keys, network bypass and cross-tenant replication
are disabled. The module creates no grants or data, including synthetic samples. The root gives
the console access to this one container while `app_environment.evaluation.enabled` is true.

## References

- [Azure Storage encryption](https://learn.microsoft.com/azure/storage/common/storage-service-encryption)
