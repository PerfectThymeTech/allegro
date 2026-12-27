# Contract: `revision` in the ticket request and the start permit

Between the browser, management and the runtime. Internal to Test Lab; no public
endpoint changes.

**Ticket request** (`POST /v1/console/tickets`): one of

```json
{"mode": "text", "requestId": "…", "revision": {"kind": "published", "revisionId": "…"}}
{"mode": "text", "requestId": "…", "revision": {"kind": "draft"}}
```

**Permit claim**: `"revision": {"id": "…", "fingerprint": "<64 hex characters>"}`.

| Case | Management | Runtime |
| --- | --- | --- |
| No `revision` | As today | As today, live revision |
| Earlier revision that passes today's checks | Signs it | Reads, compares, uses it for this session |
| Own draft without problems | Freezes a copy, signs its id | Same |
| Draft or earlier revision with problems | 422 `test_revision_rejected` | Not reached |
| Unknown revision, a copy's id, or no draft of one's own | 422 `test_revision_not_found` | Not reached |
| Draft without the editor role, or any choice with an application token | 403 `test_permission_denied` | Not reached |
| Draft where no draft store exists | 503 `test_unavailable` | Not reached |
| Same request id, other choice | 409 `test_request_conflict` | Not reached |
| Audit record or content store unavailable | 503 `test_unavailable` | Not reached |
| `null`, unknown field, bad id or fingerprint | 422 `invalid_test_request` | Refuses the permit |
| `revision` together with `origin` | Never signed | Refuses the permit |
| `revision` in a public conversation request | – | Refused as an unknown field, as today |

The copy's id appears only inside the signed permit and in the running session's
`ready` message. Naming it in a request is refused. No answer says whether somebody
else has a draft.

Compatibility: a permit without a choice has exactly today's bytes.

| Runtime | Console | With a choice |
| --- | --- | --- |
| Old | New | The runtime refuses the unknown claim; no test starts |
| New | Old | The old console can't send a choice; an old server refuses the field with 422 |
| New | New | Works |

The runtime is released first.
