# Contract: blocked tools of an agent — #165

Compatibility: additive. The endpoint is new, read-only and mounted only for the
v2 shell. No existing endpoint, page or stored document changes.

It needs a signed-in editor. Others get the existing 401 or 403 problem, with the
existing authorization audit event. Responses are `no-store`.

## `GET /v2/agents/{id}/blocked-tools`

It takes no parameters.

```json
{"toolIds": ["order-lookup"], "connectionIds": ["shop"],
  "assignments": [{"toolId": "public-search", "actionName": "search"}]}
```

`toolIds` and `connectionIds` are blocked for every agent. `assignments` are the
blocked actions of this agent only. An agent that was never published gets an
answer too, usually without assignments.

| Status | When |
| --- | --- |
| 422 | Invalid identifier, or any parameter |
| 503 | The permission record is missing, invalid or can't be read in time |

Neither answers nor problems contain who changed the record, its version, other
agents' identifiers, constraints, schemas or credential references.
