# Contract: requests of the console for keys

For the console's own pages only. Each needs a signed-in editor and the protection against forged requests that
every change has. No answer contains a key, a part of it or its length. Every answer has `Cache-Control: no-store`.

## `POST /v2/mcp-servers/key`

Enters or replaces a key. Nothing is sent to the server.

Body: `address`, `server` (its name), `header`, `secret`, `replace` (true or false). Unknown fields are refused.

Answer: `{"version", "by", "at"}`. `version` is the identifier that Key Vault gives this version of the secret.

## `POST /v2/mcp-servers/key/delete`

Body: `address`, and optionally `version`. With `version`, the key is deleted only if it is still this one.
**Cancel** uses that.

Answer: `{}`, also if there was no key. If only the last step fails, the key is already disabled and counts as missing.

## `POST /v2/mcp-servers/keys`

Body: `{}`. Answer: `{"keys": [{"keyName", "server", "by", "at", "agents"}]}`. `agents` has the names of the agents
of the live version that use this key. A deleted key isn't in the list. The page shows the keys whose server isn't in
the editor's draft as "Keys without a server".

## Changed requests

`/v2/mcp-servers/tools` and `/try` accept an optional `signIn` with the value `key`. The gateway then uses the key
of exactly this address. Without it, no key is read.

## Problems

| Status | Code | Meaning |
| --- | --- | --- |
| 403 | `permission_denied` | not an editor; the attempt is recorded |
| 403 | `mcp_keys_off` | the setting is off |
| 409 | `mcp_key_exists` | there is a key, and `replace` is false |
| 422 | `mcp_key_invalid` | the key has the wrong form, or it is also in the name, the address or the header name |
| 422 | `mcp_header_refused` | this header name can't be used |
| 422 | `mcp_key_missing` | the server needs a key, and there is none here |
| 422 | `mcp_key_refused` | the server refuses the key |
| 422 | `mcp_key_repeated` | the server repeats the key in its answer, so the answer isn't shown |
| 503 | `mcp_key_store` | the vault or the audit didn't answer, or a change took longer than 30 seconds; the page reads the list again and shows the real state |

For an agent, each of these is the answer "not available" that exists today, without a reason.

Compatibility: The two existing requests work unchanged without `signIn`. The new ones are additions. With the setting off, they answer `mcp_keys_off`.
