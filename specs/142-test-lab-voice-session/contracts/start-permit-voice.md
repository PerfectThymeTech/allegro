# Contract: `voice` in the start permit

Between the browser, management and the runtime. Internal to test sessions; no
public endpoint changes.

**Ticket request** (`POST /v1/console/tickets`)

```json
{"mode": "speech", "requestId": "…", "record": true, "voice": "marin"}
```

**Permit claim**: `"voice": "marin"`, next to `recording`.

| Case | Management | Runtime |
| --- | --- | --- |
| No `voice` | As today | As today |
| Catalog voice, voice mode | Signs it | Uses it for this session only |
| Unknown voice | 422 `invalid_test_request` | Refuses the permit |
| `voice` with text mode, or `null` | 422 | Refuses the permit |
| Same request id, other voice | 409 `test_request_conflict` | Not reached |
| Catalog can't be read in time, or Console v2 is off (no read) | 503 `test_unavailable` | Not reached |
| Changed, reused or expired permit | Refused, as today | Refused, as today |

Compatibility: a permit without a voice has exactly today's bytes and works with
every combination of old and new services. An old runtime refuses a permit with a
voice, because it refuses unknown claims. So the runtime is released first.
