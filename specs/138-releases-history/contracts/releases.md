# Contract: revision history — #138

Compatibility: additive. Both endpoints are new, read-only and mounted only for
the v2 shell. No existing endpoint, page or stored document changes.

Both need a signed-in editor. Others get the existing 401 or 403 problem, with
the existing authorization audit event. Responses are `no-store`.

## `GET /v2/revisions`

`before` (optional, at least 1) asks for revisions with a lower number.

```json
{"revisions": [{"id": "revision-…", "number": 13, "publishedAt": "2026-12-02T09:14:00Z",
  "author": "System Administrator", "title": "Billing Desk", "live": true}], "next": 12}
```

Without `before`, the live revision comes first, followed by up to 19 earlier
ones. Otherwise up to 20. `next` is the `before` value for the next page, or
`null` at the end.

## `GET /v2/revisions/{id}/changes`

`against` (optional) is the revision to compare with; by default the previous
one. Changes read from `against` to `{id}`.

```json
{"revision": {}, "against": {}, "changes": [{"kind": "Agent", "title": "Billing Desk · Prompt",
  "summary": "Changed", "added": 1, "removed": 1,
  "lines": [{"kind": "removed", "old": 4, "new": null, "text": "…"}]}]}
```

`revision` and `against` are rows as above. `against` is `null` and `changes`
empty for the first revision.

| Status | When |
| --- | --- |
| 404 | A named revision does not exist |
| 422 | Invalid parameter, or the same revision twice |
| 503 | The store is unavailable or a revision fails its integrity check |

Problems never contain configuration content.
