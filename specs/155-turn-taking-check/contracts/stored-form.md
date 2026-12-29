# Contract: stored form of the check

Only the management app reads and writes these records. Two versions of it can run side by side for a
moment during a deployment. The runtime gets no new request.

Compatibility: additive for the new image, which reads everything stored before without a change. An older image is strict and refuses a message with `stretches`, a judge of the type `turn_taking` and a result with the cause `no_times`. Every voice call that the new image stores has `stretches`, also without such a judge. Only a newer image can read them again. No release depends on both reading them.

A turn-taking judge:

```json
{
  "type": "turn_taking", "name": "Turn-taking", "scale": "pass_fail", "reads": ["transcript"],
  "appliesTo": "callers", "channels": "voice", "answerMs": 2000, "stopMs": 500, "overlapMs": 300,
  "restartFails": true, "gate": false, "gateThreshold": 95, "unsureToPeople": false
}
```

The new part of a message of a call:

```json
{
  "startedAt": "2026-12-29T10:00:00Z", "stoppedAt": "2026-12-29T10:00:04Z",
  "stretches": [
    {"startedAt": "2026-12-29T10:00:00Z", "stoppedAt": "2026-12-29T10:00:01.500000Z", "words": 0},
    {"startedAt": "2026-12-29T10:00:02Z", "stoppedAt": "2026-12-29T10:00:04Z", "words": 5}
  ]
}
```

The first stretch always has 0 `words`. Unknown fields are refused, as in every stored record.
