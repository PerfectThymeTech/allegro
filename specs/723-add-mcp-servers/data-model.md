# Data model: Add MCP servers and their tools in the console

Nothing new is stored outside a version. New fields exist only where they have a value.

## Server (`mcpConnections`, exists)

| Field | Change | Rule |
| --- | --- | --- |
| `address` | new, optional | a public HTTPS address in its one spelling (plan, *How we make sure that an address is public*) |
| `credentialRef` | absent if `address` is there | never both and never neither |
| `connectionId` | same field | calculated from `address` for a server from the console |
| `approvedEndpointRef` | same field | equals `connectionId` for a server from the console |
| name, tools, on or off | unchanged | |

## Tool (`reviewedCapabilities`, exists)

`allowed` is new and optional. A tool has it exactly if its server has an `address`.

| Field of `allowed` | Rule |
| --- | --- |
| `description` | the text the editor saw, at most 4,096 characters, also empty |
| `readOnly` | what the server said: `true`, or absent if it says nothing |
| `allowedBy` | the identifier of the editor, written by the console's server |
| `allowedAt` | the time in UTC, written by the console's server |

`inputSchema` holds the inputs the editor saw, at most 16 KiB. The fields of the result are always
`result` and `note`.

Integrity: A version with such a server is refused if the address isn't public, the server also has a `credentialRef`, an identifier doesn't match the address and the name, a tool is marked as changing data, the server has more than 128 tools, or `allowed` is missing. The browser's values for `allowedBy` and `allowedAt` are never used. The stored record of who allowed a tool stays with every later version as long as the tool is the same.

Transition: A tool from the server is **not allowed**, then **allowed in a draft**, then **live** after publishing. If the server offers something else, it is **Changed** and its calls are refused. **Allow again** writes a new `allowed` into the draft, and publishing makes it live. Removing a tool or a server changes the draft only, and earlier versions keep what they had. Existing versions aren't rewritten and keep their hash.

## States on the page

These are calculated and never stored: **Off** (the server is turned off, blocked or the setting is off), **Not
reachable** (the list can't be read), **Changed** (at least one allowed tool differs or is gone), **OK**.
If several apply, the first one in this order is shown.

## What the runtime gets

The name, `inputSchema` and the description. The address, the person and the time stay in the console.
