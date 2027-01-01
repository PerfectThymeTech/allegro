# Data model: A cancelled voice start frees its test slot at once

No stored field, format or allowed value changes. What changes is how the record of an
interrupted first voice attempt ends:

| Moment | Record of the attempt before | Now |
| --- | --- | --- |
| Interrupted before the write | none | the same |
| Interrupted after the write, before it is sent | open until the sweep | settled as unconfirmed, then the close frees the slot |
| Result of the write unknown | open until the sweep, if it was stored | settled as unconfirmed once the store answers within the time limit, otherwise the sweep as before |
| Not interrupted | open until the voice session ends | the same |

"Settled as unconfirmed" is the existing form for a voice attempt without a receipt of its end.
The second attempt already uses it. The field `unconfirmed` of the log event `test.slot` stays false,
because nothing was sent and so no end is missing.
