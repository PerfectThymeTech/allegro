# Data model: MCP servers with a key or a sign-in

## Sign-in of a server (`mcpConnections[].signIn`, new, in the version)

| Field | Rule |
| --- | --- |
| `kind` | `key`, the only value for now |
| `keyName` | equals `<connectionId>-key`, calculated by the console's server |

It is absent for a server without a sign-in, and only a server with an `address` can have it. `credentialRef` stays
absent for these servers.

## Key of an environment (`Key`, one secret in the Key Vault for tools)

| Part | Content |
| --- | --- |
| Name | `<connectionId>-key` |
| Value | `address`, `header`, `secret`, `server`, `by`, `at` |
| Tags | none |

`server` is the name of the server, `by` the name of the editor, and `at` the time in UTC. The value is read only
inside the gateway's application: for a call, for a list, and to compare the header name when a key is replaced. Only
`server`, `by` and `at` leave it. The name of the editor is shown on the page. The audit has the editor's identifier.

A secret that is disabled or deleted counts as missing everywhere.

| Field of `Key` | Rule |
| --- | --- |
| `address` | the address of the server exactly as in the version |
| `server`, `by`, `at` | set by the console's server; `by` and `at` never come from the browser |
| `secret` | 8 to 4,096 visible ASCII characters, blanks only inside; not in the name, the address or the header name |
| `header` | the rule for header names in the plan |

## Audit record (`AuditRecord`, exists, new values)

| Field | Values |
| --- | --- |
| `action` | `tool-key.enter`, `tool-key.replace`, `tool-key.delete` |
| `reasonCode` | `key_change_started`, `key_change_done`, `dependency_unavailable` |
| `serverId` | the identifier of the server; only on these records |
| `changedFields` | `secret`, `header`; on both records of a replacement |

Integrity: A version is refused if `signIn` is on a server without an address, if the kind is unknown, if `keyName` isn't the calculated name, or if it has any other field. A secret isn't used if the address in it isn't the address of the call, if a part is missing, or if it has the wrong form. Entering and replacing checks the form first, then writes the audit record, then the vault. At most one version of a secret is enabled when a change has ended. If a change is cut off after its 30 seconds, an older one can stay enabled until the next change; calls always use the newest.

Transition: A key is **missing**, then **entered**, then any number of times **replaced**, then **deleted**, which is the same as missing for every call. Entering again after that makes a new version of the same secret. A server gets a sign-in or loses it only by publishing. If it loses it, its key stays until an editor deletes it, and no call reads it. Existing versions aren't rewritten and keep their hash.

## States on the page

Calculated and never stored: **Off**, **Key missing**, **Key refused**, **Not reachable**, **Changed**, **OK**. The
first one in this order is shown.
