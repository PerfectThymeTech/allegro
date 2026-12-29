# Data model: Words spoken while a long call is condensed stay in the history

No field, format or allowed value changes. The history of a voice call is only kept in
memory.

| Entry | After condensing, before | After condensing, now |
| --- | --- | --- |
| Chosen for the account | replaced by the account | the same |
| Kept verbatim, or newer than the condensed part | stays | the same |
| Recorded while the account is written | lost | stays, placed by its start time |
| Still being spoken when condensing ends | recorded later | the same |
