# data-store

Creates a serverless Cosmos DB for NoSQL account with one database and five default containers,
with identity-only data roles scoped per container. Conversation metadata is optional.

## Purpose

Holds the agent configuration, its audit entries, call sessions, call audit entries and text
conversation history, plus content-free conversation records and model last-call metadata.

## Inputs

See [variables.tf](variables.tf). `data_roles` maps a name to a principal and the containers it may use.
`records_principal_id` is the runtime managed identity, not a human or management principal.
`records_enabled` defaults to false. A plan without it omits the `conversation-records` container, index,
procedure and dedicated role and assignment. It creates the storage only: the runtime's own setting
starts and stops recording. The value does not control voice audio.
`evaluation_storage` defaults to false. When selected, it creates three containers without TTL:
`evaluation-control` (`/organizationId`), `evaluation-records` (`/bucket`) and `evaluation-audit`
(`/dayBucket`). None is a valid role target until `evaluation_enabled` is true as well. Then the role
named `management` may use them, and items in `evaluation-records` and `evaluation-audit` expire
after 30 days unless an item sets its own TTL. Switched off again, the containers and their items stay.
`notifications_enabled` defaults to false. When selected, it creates `notifications` (`/owner`),
whose items expire after 30 days, and allows it as a target of the role named `management` only.
Switched off again, the container and its items are deleted.

## Outputs

See [outputs.tf](outputs.tf): account ID, name, endpoint, database name and whether all
metadata bindings are in the configuration (`records_bound`, not a readiness check).

## Behavior and failure

- Containers: `configuration` (`/organizationId`, no default TTL), `configuration-audit` and `call-audit`
  (`/dayBucket`), `call-sessions` (`/id`), `text-conversations` (`/ownerKey`, item TTL).
- `textOrder` reads one item in the supplied history partition on the primary.
  It returns only an ETag match and the saved and goodbye orders. No new
  role, write or TTL change. The runtime calls it only while it records.
- `conversation-records` (`/id`) uses item TTL from the last write, with `-1` for the two
  model summaries. A descending `(startedAt, id)` index supports newest-first paging.
- Contributor grants naming records or an unknown container fail validation. The dedicated
  runtime assignment permits metadata, point reads, queries (including the required change
  feed permission), create and conditional replace, not delete. Management reads via the API.
  Existing addresses move to protected instances. Once created, a plan with `records_enabled` false
  would delete them and fails. To stop recording, leave it `true` and switch the runtime off. See
  [roll back or restore](../../../../../docs/runbooks/conversation-records.md#roll-back-or-restore);
  never remove guards, grants or retained data to roll back.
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
