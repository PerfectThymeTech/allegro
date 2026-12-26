# Data model: A stopped voice call always ends as stopped

No stored data, message field or allowed value changes. The feature changes only
which existing result is chosen when tasks finish together.

| Finished together | Last message | `test.session.failure` | `test.slot` failure |
| --- | --- | --- | --- |
| Handled stop and a failed task | `ended`, `stopped` (was `error`) | none (was recorded) | none (was `live_connection`) |
| Handled stop and a finished goodbye | `ended`, `stopped` (was the goodbye's code) | none | none |
| Finished goodbye, no stop | `ended`, the goodbye's code | none | none |
| Failed task, no stop | `error` | recorded | recorded |
| Lost browser or invalid message | as today | as today | as today |

A stop whose end the voice service never confirms still records
`live_unconfirmed`. That is a cleanup result, not a failed call, and it stays
as it is.
