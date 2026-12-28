# Contract: export file

UTF-8 JSON Lines, type `application/jsonl`, one object per line, each line ending with a line
break. The name is `allegro-conversations-<export time>.jsonl`, with the time as
`20261228T161234Z`.

## First line

```json
{"kind": "export", "schemaVersion": "1.0.0", "exportedAt": "2026-12-28T16:12:34.093000Z", "environment": "Integration", "filters": {"from": "2026-12-21T16:10:00.000000Z", "to": "2026-12-28T16:10:00.000000Z", "outcome": {"id": "tool_timeout", "name": "Tool timeout"}}, "count": 128, "mayBeIncomplete": false}
```

- `filters` always has `from` (included) and `to` (excluded). Each chosen filter adds
  `channel`, `outcome`, `community`, `revision`, `agent` or `tool` with the id and the name
  that the page showed.
- `environment` is the name in the console's sidebar, or empty if none is configured.
- `count` is the number of lines that follow, 1 to 1,000. Together they take at most 10 MB
  (10,000,000 bytes).
- `mayBeIncomplete` is `true` if the runtime reported for any page that it can't rule out
  further matches.

## Each further line

One conversation, newest first, with the fields of `Record` in the
[runtime's contract](../../../code/contracts/conversation-records.openapi.json), unchanged, and
one more:

```json
{"names": {"agents": {"a-billing": "Billing Desk"}, "communities": {"c-money": "Money"}}}
```

`names` holds every agent and community id that the line contains, with its name in the
revision that the conversation started with, or "Unknown agent" or "Unknown community". A test on
a draft names a frozen copy (`test-copy-…`) in `revision`, so all its names are unknown.

The file never holds what was said, tool arguments or results, or who called. The record has
no field for them, and the reader refuses fields that it doesn't know.

Compatibility: this is the first version. New optional fields may be added, so readers should
ignore fields they don't know. Removing or changing a field needs a new `schemaVersion`. The
runtime's contract and the audit records that exist today don't change.
