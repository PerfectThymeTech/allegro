# data-store

Creates a serverless Cosmos DB for NoSQL account with one database and the five containers the
applications use, with identity-only data roles scoped per container.

## Purpose

Holds the agent configuration, its audit entries, call sessions, call audit entries and text
conversation history.

## Inputs

See [variables.tf](variables.tf). `data_roles` maps a name to a principal and the containers it may use.
`evaluation_storage` defaults to false. When selected, it creates three empty containers without
TTL: `evaluation-control` (`/organizationId`), `evaluation-records` (`/bucket`) and
`evaluation-audit` (`/dayBucket`). None is a valid role target.

## Outputs

See [outputs.tf](outputs.tf): account ID, name, endpoint and database name.

## Behavior and failure

- Containers: `configuration` (`/organizationId`, no default TTL), `configuration-audit` and `call-audit`
  (`/dayBucket`), `call-sessions` (`/id`), `text-conversations` (`/ownerKey`, item TTL).
- A role naming another container fails validation.
- The account uses `Strong` consistency. The applications request Strong reads, and a request can only
  relax the account's level, so a weaker account is expected to refuse them.
- Strong reads cost [twice the request units](https://learn.microsoft.com/azure/cosmos-db/consistency-levels#consistency-levels-and-throughput)
  of session reads. Writes cost the same.

To move an existing account from `Session` to `Strong`:

1. Check that the plan updates the account in place. Never apply a plan that replaces it: that deletes
   its data.
2. Apply the account change before deploying applications that depend on it.
3. Restart the applications. Their Cosmos DB client
   [reads the account's level at startup](https://learn.microsoft.com/azure/cosmos-db/consistency-levels#configure-the-default-consistency-level).

## Security assumptions

Local authentication is off and public access is disabled. A private endpoint is created by the root
with the `private-endpoint` module. Each application can reach only its own containers.

## References

- [Cosmos DB data-plane RBAC](https://learn.microsoft.com/azure/cosmos-db/how-to-setup-rbac)
