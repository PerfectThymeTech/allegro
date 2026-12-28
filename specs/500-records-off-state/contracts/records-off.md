# Contract: records that are switched off (1.2.0)

The complete contract is
[conversation-records.openapi.json](conversation-records.openapi.json). It replaces 1.1.0
of issue 350. Only one answer is new.

## Answer

All four reads answer this when the environment has no record store:

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store

{"error": {"code": "records_off"}}
```

- `401`, `403` and `400` still come first, so only an authorized caller with a valid
  request learns that records are off.
- `records_unavailable` stays for everything else: the store can't be read, all reads are
  busy, the answer is too large or the deadline has passed.
- `Prefer: turn-latency` changes nothing here.

Compatibility: The status stays 503. A console from before 1.2.0 doesn't know the code and shows today's errors. A new console with an older runtime gets `records_unavailable` and shows today's errors too. So both can be deployed and rolled back in any order.
