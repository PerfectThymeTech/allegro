# Contract: `firstSoundMs` in `turn.timing`

Extends the turn timing in [`docs/conversation-endpoints.md`](../../../docs/conversation-endpoints.md).
Everything else of the event stays as it is, also when it is sent and who gets it.

| Field | Mode | Meaning |
| --- | --- | --- |
| `firstSoundMs` | `speech` | From caller stops to the first audible frame that is sent afterwards: a remark during the wait or the answer. The same start as `totalMs`. |
| | `text` | Not present |

- `0 ≤ firstSoundMs ≤ totalMs`.
- `null` exactly if `totalMs` is `null`.
- Speech that started before the caller stopped isn't a first sound.
- If `estimated` is true, it applies to both times.

For example, a remark after 1.9 s and an answer after 8.4 s give `"firstSoundMs": 1900` and
`"totalMs": 8400`.

Who asks: the console asks with `turnTiming` on the side of the agents in every simulated call. The
side of the simulated caller doesn't ask.

Compatibility: The field is new and optional for the reader. The console is deployed first. A client that doesn't ask sees no difference.

| Console | Runtime | Result |
| --- | --- | --- |
| new | new | both times |
| new | older | the answer is shown, the first sound says "Not measured" |
| older | new | Test Lab drops the event and logs `test.turn_timing.dropped`; the test goes on without its time breakdown |
