# data-store

Creates a serverless Cosmos DB for NoSQL account with one database and the six containers the
applications use, with identity-only data roles scoped per container.

## Purpose

Holds the agent configuration, its audit entries, call sessions, call audit entries and text
conversation history, plus content-free conversation records and model last-call metadata.

## Inputs

See [variables.tf](variables.tf). `data_roles` maps a name to a principal and the containers it may use.
`records_principal_id` is the runtime managed identity, not a human or management principal.

## Outputs

See [outputs.tf](outputs.tf): account ID, name, endpoint and database name.

## Behavior and failure

- Containers: `configuration` (`/organizationId`, no default TTL), `configuration-audit` and `call-audit`
  (`/dayBucket`), `call-sessions` (`/id`), `text-conversations` (`/ownerKey`, item TTL).
- `textOrder` reads one item in the supplied history partition on the primary.
  It returns only an ETag match and the saved and goodbye orders. No new
  role, write or TTL change. Deploy before enabling recording; disable and
  drain the recorder before removing the procedure.
- `conversation-records` (`/id`) uses item TTL from the last write, with `-1` for the two
  model summaries. A descending `(startedAt, id)` index supports newest-first paging.
- Contributor grants naming records or an unknown container fail validation. The dedicated
  runtime assignment permits metadata, point reads, queries (including the required change
  feed permission), create and conditional replace, not delete. Management reads via the API.
  Deploy before enabling writes. On rollback drain writes and preserve the container and TTL.

## Security assumptions

Local authentication is off and public access is disabled. A private endpoint is created by the root
with the `private-endpoint` module. Each application can reach only its own containers.

## References

- [Cosmos DB data-plane RBAC](https://learn.microsoft.com/azure/cosmos-db/how-to-setup-rbac)
