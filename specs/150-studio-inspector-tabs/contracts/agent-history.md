# Contract: agent history — #150

Compatibility: additive. The endpoint is new, read-only and mounted only for the
v2 shell. No existing endpoint, page or stored document changes.

It needs a signed-in editor. Others get the existing 401 or 403 problem, with the
existing authorization audit event. Responses are `no-store`.

## `GET /v2/agents/{id}/revisions`

`before` (optional, at least 1) asks for revisions with a lower number.

```json
{"revisions": [{"number": 7, "publishedAt": "2026-11-25T10:26:00Z",
  "author": "System Administrator", "created": false}], "next": 7}
```

Up to ten revisions that changed the agent, newest first, starting at the live
one. `next` is the `before` value for older ones, or `null` when the list ends
with the revision that created the agent. An agent that was never published has
an empty list.

| Status | When |
| --- | --- |
| 422 | Invalid identifier or parameter |
| 503 | The store is unavailable or the history has a gap |

Neither answers nor problems contain prompt text, agent names or account IDs.
