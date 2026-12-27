# Contract: latency of turns in record reads (1.1.0)

The complete contract is
[conversation-records.openapi.json](conversation-records.openapi.json). This page
explains what is new compared with 1.0.0.

## Asking

```http
GET /v1/conversation-records/aggregates?from=2026-12-01T00:00:00Z&to=2026-12-02T00:00:00Z&bucket=hour
Prefer: turn-latency
```

- The word is `turn-latency`, in upper or lower case. It can stand in a
  comma-separated list with other preferences, which are ignored.
- Without it, detail, list and totals have the same fields as in 1.0.0.
- `live` ignores it. Errors and status codes don't change.

## Answer

In a record (detail and list):

```json
{"latency": {
  "audible": {"turns": 12, "estimated": 1, "p50Ms": 1314, "p95Ms": 2676},
  "reply": null
}}
```

In `counts` of each bucket and in `totals`, with p99:

```json
{"latency": {
  "audible": {"turns": 940, "estimated": 31, "p50Ms": 1314, "p95Ms": 2676, "p99Ms": 5449},
  "reply": {"turns": 410, "estimated": 0, "p50Ms": 1570, "p95Ms": 3197, "p99Ms": 6509}
}}
```

| Case | Value |
| --- | --- |
| No timed turn of this kind | `null`, never 0 |
| Record from before 1.1.0 | Both `null`; adds nothing to totals and isn't counted separately |
| Exact value from 100 to 60,000 ms | At most 10 percent off |
| Longer waits | Count as 60,000 |
| Below 100 ms | 50 |

## Compatibility

Compatibility: every combination of versions works, because the new fields are sent only when asked for and an older runtime ignores the header.

| Runtime | Console | Result |
| --- | --- | --- |
| 1.1.0 | older | Doesn't ask; gets the fields of 1.0.0 |
| older | newer | Asks; the header is ignored; `latency` is missing and the console reads the rest |
| 1.1.0 | newer | All values |

`schemaVersion` in a record stays `1.0.0`. The recommended order is console
first. Going back to an older **runtime** after records with timing were stored
has the limits described in [research R8](../research.md#r8-going-back-to-an-older-runtime).
