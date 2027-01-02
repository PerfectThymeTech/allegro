# Contract: stored configuration, schema version 2.8.0

```json
{
  "connectionId": "mcp-0123456789abcdef0123456789abcdef",
  "name": "Orders",
  "address": "https://orders.example.com/mcp",
  "signIn": {"kind": "key", "keyName": "mcp-0123456789abcdef0123456789abcdef-key"}
}
```

The other fields of a server stay as in 2.7.0.

- Only a version with at least one `signIn` has the schema version 2.8.0. All others are written as before.
- No version, draft, file or record has the key, the client ID, the sign-in address, the scope, the header name, or
  who entered the key.
- The runtime gets the same servers as today, without `address` and without `signIn`.
- An exported file has `signIn` with both fields, as soon as
  [#771](https://github.com/PerfectThymeTech/allegro/issues/771) brings these servers into the file.

Compatibility: Versions up to 2.7.0 load, publish and run unchanged. An older console or runtime refuses 2.8.0, so the runtime is deployed first. Before going back to an older console, a version without `signIn` must be live and no draft may have it.
