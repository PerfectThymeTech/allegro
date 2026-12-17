# evaluation-storage

Creates a regional, locally redundant (`Standard_LRS`) storage account and a private
`evaluation` container for case text, transcripts and audio. The foundation accepts
only synthetic and non-personal data. The lifecycle rule does not enable real-data use.

## Inputs

- `name`: globally unique storage account name.
- `resource_group_id`: resource ID of the application resource group.
- `location`: application region for the originals (Sweden Central).
- `tags`: optional map of environment and ownership tags, default `{}`.

## Outputs and access

The [application root](../../app_environment/evaluation.tf) uses `id` for the Blob
private endpoint and `container_id` to scope access for the separate API and purge
managed identities. The module uses the Azure management plane; neither CI nor the
deployer needs Blob data access. Public network access, anonymous reads and shared
keys are disabled. Clients must use HTTPS with TLS 1.2 or later.

## Retention and deletion

Synthetic and non-personal content stays until deleted. Blob versioning, change
feed, blob and container soft delete, and point-in-time restore are disabled.

The lifecycle policy targets only block blobs under `evaluation/` tagged
`classification=real` more than 89 days after **blob creation**. It is a fallback,
not a deadline guarantee or proof of deletion. Copies can have a later creation
time than the original. Restricted content remains inaccessible; the service and
independent purge job use first storage to enforce the day-89 cutoff and verify
removal by day 90. Follow the [deletion runbook](../../../../../docs/runbooks/evaluation.md#delete-and-verify)
to check inventory and audit evidence and escalate unverified deletions.
