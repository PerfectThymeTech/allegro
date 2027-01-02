# Data model: MCP servers with a key or a sign-in

## Sign-in of a server (`mcpConnections[].signIn`, new, in the version)

| Field | Rule |
| --- | --- |
| `kind` | `key` or `client` |
| `keyName` | equals `<connectionId>-<kind>`, calculated by the console's server |

It is absent for a server without a sign-in, and only a server with an `address` can have it. `credentialRef` stays
absent for these servers.

## Key of an environment (one secret in the Key Vault for tools)

| Part | Content |
| --- | --- |
| Name | `<connectionId>-key` or `<connectionId>-client` |
| Value, for `key` | `address`, `header`, `secret` |
| Value, for `client` | `address`, `tokenAddress`, `clientId`, `scope` (may be empty), `secret` |
| Tags | `server`: its name; `by`: the name of the editor; `at`: the time in UTC |

The value is read only inside the gateway's application: for a call, and to compare the details when a key is
replaced. The name of the editor is shown on the page. The audit has the editor's identifier.

## Access from a sign-in service (memory only)

The text, its end, and the version of the secret it came from. It is gone after a restart.

## Audit record (exists, new values)

| Field | Values |
| --- | --- |
| `action` | `tool-key.enter`, `tool-key.replace`, `tool-key.delete` |
| `reasonCode` | `key_change_started`, `key_change_done`, `dependency_unavailable` |
| `serverId` | the identifier of the server; only on these records |
| `changedFields` | `secret`, `header`, `client_id`, `token_address`, `scope`; only on a finished replacement |

Integrity: A version is refused if `signIn` is on a server without an address, if the kind is unknown, if `keyName` isn't the calculated name, or if it has any other field. A secret isn't used if the address in it isn't the address of the call, if a part is missing, or if it has the wrong form. Entering and replacing checks the form first, then writes the audit record, then the vault. One server can have two secrets, one of each kind, and they are independent.

Transition: A key is **missing**, then **entered**, then any number of times **replaced**, then **deleted**, which is the same as missing for every call. Entering again after that makes a new version of the same secret. A server gets a sign-in, loses it or changes its kind only by publishing. Existing versions aren't rewritten and keep their hash.

## States on the page

Calculated and never stored: **Off**, **Key missing**, **Key refused**, **Not reachable**, **Changed**, **OK**. The
first one in this order is shown.
