# Contract: draft review — #154

Compatibility: additive. The endpoints and the `load` action exist only in the synthetic draft composition. Existing `/draft/v1` and `/v2/revisions` requests and responses keep their shape, and every deployed composition keeps serving none of the draft routes.

Every call needs a signed-in editor and the origin and session checks of
[#129](../../129-per-user-drafts/contracts/drafts.md). Others get the existing
401 or 403 problem without draft data. Responses are `no-store`.

## `GET /draft/v1/drafts`

```json
{"drafts": [{"id": "…", "mine": true, "author": "Ada Example", "items": 2,
  "savedAt": "2026-12-26T09:14:00Z"}]}
```

## `GET /draft/v1/drafts/{id}`

For an open draft, `history` is the newest N recorded actions, newest first.
The optional `?history=N` accepts an integer from 20 to 1000 inclusive and
defaults to 20. Invalid or repeated values return 422. `more` reports whether
older actions exist beyond the returned entries, even at the limit.

```json
{"state": "open", "draft": {}, "base": 12, "live": 13, "outdated": true,
  "changes": [{"key": "Agent:agents:…", "kind": "Agent", "title": "Billing Desk",
    "summary": "Changed", "added": 1, "removed": 1, "overlap": false, "lines": []}],
  "overlapUnavailable": false,
  "history": [{"action": "Saved", "at": "2026-12-26T09:14:00Z"}], "more": false}
```

`draft` is a row as above. `state` is `open`, `published`, `discarded` or
`gone`; for the last three only `state` is returned. An unknown ID answers
`gone`. No answer contains a version, account ID or owner value: the author's
page takes its version from `GET /draft/v1`.

Both read endpoints return a retryable 503, not partial results, when the
in-memory draft or history scan exceeds its budget.

## `PUT /draft/v1` with `load`

```json
{"operation": "…", "version": "…", "liveEtag": "…", "action": "load",
  "revision": "revision-…", "replace": false}
```

It writes only the caller's own draft and answers like the other draft actions.

| Status | When |
| --- | --- |
| 409 | The version or live revision moved on, or `replace` doesn't match whether a draft exists |
| 422 | Unknown revision; content equal to live (issue `revision_matches_live`); or content that fails today's validation, with its issues |
| 503 | The store is unavailable or its limit is reached |

Every refusal leaves the draft and live unchanged. Problems and logs never
contain draft or revision content or an author name.
