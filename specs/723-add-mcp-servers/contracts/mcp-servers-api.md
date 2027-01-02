# Contract: requests of the console for MCP servers

Two new requests, for the console's own pages only. Both need a signed-in editor and the same protection
against forged requests as every other change. Both contact the server, and neither saves anything.

## `POST /v2/mcp-servers/tools`

Body: `{"address": "https://learn.microsoft.com/api/mcp"}`

Answer: `{"tools": [{"name", "description", "inputSchema", "mark", "problem"}]}`

- `mark` is `reads`, `changes` or `unknown`.
- `problem` is absent, or the reason why the tool can't be chosen: `changes_data`, `too_large` or
  `invalid_inputs`.

## `POST /v2/mcp-servers/try`

Body: `{"address", "tool", "inputs", "confirmed"}`. `confirmed` must be `true` if the mark is `unknown`.

Answer: `{"result", "note", "durationMs"}`. `note` is absent if the result is complete.

A tool that the server marks as changing data is refused. So is a blocked server or tool.

## Problems

Each answer has a fixed code and no text from the server. Without the editor role, the answer is the same
403 as for every other request of the editor, and nothing about servers is returned.

| Status | Code | Meaning |
| --- | --- | --- |
| 403 | `mcp_servers_off` | the setting is off |
| 403 | `mcp_blocked` | a manager has blocked this server or tool |
| 403 | `mcp_tool_changes_data` | the server marks the tool as changing data |
| 422 | `mcp_address_refused` | the address isn't allowed |
| 422 | `mcp_inputs_invalid` | the inputs don't match, or the confirmation is missing |
| 422 | `mcp_sign_in_needed` | the server asks for a sign-in |
| 422 | `mcp_not_a_server` | the address answers, but not as an MCP server |
| 422 | `mcp_no_tools`, `mcp_too_many_tools` | no tool, or more than 128 |
| 422 | `mcp_tool_gone` | the server doesn't offer this tool any more |
| 429 | `mcp_busy` | four requests are running already |
| 503 | `mcp_not_reachable` | no connection, the address isn't public when connecting, a redirect, or an answer beyond the limits |
| 504 | `mcp_too_slow` | no answer within 10 seconds |

A name that leads to an inner address gets the same answer as one that doesn't exist. So the page can't be
used to explore the inner network.

Compatibility: Both requests are new, and no existing request changes. The request that the runtime uses to call a tool keeps its form: a result has the fields `result` and `note`, and a changed tool is answered with the existing 403.
