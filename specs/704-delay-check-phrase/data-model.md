# Data model: The wait before the automatic acknowledgement

Nothing is stored. No record, format or allowed value changes. The only new state is in memory,
one object per replica.

## AcknowledgementDelay

| Field | Start value | Becomes true when |
| --- | --- | --- |
| `refused` | false | the service refuses an attempt because of the setting |
| `accepted` | false | a session that asked for the setting begins, whether the service confirms the time or not |

Neither goes back to false until the replica restarts. `refused` wins over `accepted`.

| State | First attempt | Second attempt |
| --- | --- | --- |
| Nothing known yet | with the setting | without it |
| Accepted | with the setting | with the setting |
| Refused | without it | without it |

All calls of the replica run on one event loop, and each field is only ever set to true. So calls
that start at the same time need no lock.
