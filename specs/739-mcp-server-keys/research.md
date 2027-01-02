# Research: MCP servers with a key or a sign-in

## Decisions

**Where a key is stored.** Decision: one secret for each server and kind in a second Key Vault. Rationale: the issue
asks for it, and a mistake with one vault doesn't open the other. Alternatives: the vault of the platform (mixes
rights), an encrypted field in Cosmos DB (own key management, and a backup would contain it).

**How a key is bound to an address.** Decision: the name is calculated from the address, and the value repeats the
address. Rationale: a wrong name or a changed version finds no key. Alternatives: the name from the version (an edited
version could point to another key), a table of names (a second thing that can be wrong).

**When a key is read.** Decision: for each call, without a cache. Rationale: FR-004 asks for an effect from the next
call. Alternative: a cache of a minute (a deleted key would still work).

**Library.** Decision: `azure-keyvault-secrets` 4.12.0. Rationale: it checks the sign-in of the vault and saves code.
Its loggers belong to `azure`, which the console already limits to warnings. Alternative: own HTTP calls.

**Role.** Decision: a role of our own with exactly these data actions below `Microsoft.KeyVault/vaults/secrets/`:
`getSecret/action`, `setSecret/action`, `readMetadata/action`, `update/action`, `recover/action` and `delete`.
Rationale: backup, restore and purge aren't needed. The names were checked against
[Microsoft's list](https://github.com/MicrosoftDocs/azure-docs/blob/main/articles/role-based-access-control/permissions/security.md)
on 2 January 2027. Alternative: a built-in role that may do everything with secrets.

**Network of the vault.** Decision: no public access and no exception for Azure services (`bypass = "None"`).
Rationale: FR-020 allows only the private connection. The module sets the exception for the existing vault, so it
becomes an input with the present value as default.

**Client credentials.** Decision: HTTP Basic (RFC 6749, 2.3.1). Alternative: client ID and secret in the body, which
the RFC doesn't recommend. A service that accepts only that doesn't work for now.

**Terraform switch.** Decision: an optional object `tool_keys` with the name of the vault and `enabled`, off by
default, as for recordings. Absent: nothing is planned. With `enabled = false`: the vault exists, and the console
doesn't know it.

**What exists and stays.** `PinnedTransport`, the blocks, the comparison of tools, the check of results, the editor
role and the refusal of events that the page framework would log with their values.

## Independent review

In progress. The findings and what was done about them follow here before the approval is asked for.
