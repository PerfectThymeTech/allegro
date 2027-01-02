# Contract: stored configuration, schema version 2.9.0

```json
{
  "connectionId": "mcp-0123456789abcdef0123456789abcdef",
  "name": "Orders",
  "address": "https://orders.example.com/mcp",
  "signIn": {"kind": "key", "keyName": "mcp-0123456789abcdef0123456789abcdef-key"}
}
```

The other fields of a server stay as they are. 2.9.0 is the next free number, because #750 takes 2.8.0. If 2.9.0 is
taken when this part is built, the next free one is used.

- Only a version with at least one `signIn` has the schema version 2.9.0. All others are written as before.
- No version, draft, file or record has the key, the header name, or who entered the key.
- The runtime gets the same servers as today, without `address` and without `signIn`.
- An exported file has `signIn` with both fields, as soon as
  [#771](https://github.com/PerfectThymeTech/allegro/issues/771) brings these servers into the file.

Compatibility: Versions up to 2.8.0 load, publish and run unchanged. An older console or runtime refuses 2.9.0, so the runtime is deployed first. Before going back to an older console, a version without `signIn` must be live and no draft may have it.
