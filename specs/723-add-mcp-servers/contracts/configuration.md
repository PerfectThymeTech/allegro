# Contract: configuration 2.7.0

`code/contracts/configuration.schema.json` is generated from the models and gets these optional fields:

- on a server: `address`. A server has either `address` or `credentialRef`, never both and never neither;
- on a tool: `allowed` with `description`, `readOnly`, `allowedBy` and `allowedAt`.

Example, shortened:

```json
{
  "mcpConnections": [
    {
      "connectionId": "mcp-1f0c…",
      "displayName": "Microsoft Learn",
      "address": "https://learn.microsoft.com/api/mcp"
    }
  ],
  "reviewedCapabilities": [
    {
      "connectionId": "mcp-1f0c…",
      "displayName": "microsoft_docs_search",
      "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}},
      "allowed": {
        "description": "Search official documentation …",
        "readOnly": true,
        "allowedBy": "…",
        "allowedAt": "2027-01-02T09:00:00Z"
      }
    }
  ]
}
```

**What the runtime reads.** The same version number. A server has neither `address` nor `credentialRef`.
Each action of a tool from the console has an optional `description`.

Compatibility: 2.7.0 is written only for a version that has one of the new fields. All other versions keep their number, content and hash. The new runtime and console read all versions from before. An older runtime refuses 2.7.0, so the runtime is deployed first, and the setting stays off until then. Unknown fields are refused as today.
