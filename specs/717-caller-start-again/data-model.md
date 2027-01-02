# Data model: A test run starts a call once more when the simulated caller breaks first

One optional fact is added to a stored call of a run (`CallerItem`).

| Field | Type | Meaning |
| --- | --- | --- |
| `startedTwice` | true or false, default false, left out when false | The first start failed on the caller's side before the first word, so the call gets or had its second start. |

Integrity: The field is only ever set from false to true, in the same write that puts the call back to waiting, and never for a written conversation. A call with it that fails becomes an error, so a call has at most two starts, also after waiting or a restart. That write also clears the time of the start, the technical caller, the conversation and the recording of the first start, as for a start that the runtime refused.

Transition: No migration is needed. Stored runs have no such field and keep their form and verdict. An image from before this change can't read a run in which a call was started twice, because stored records allow no unknown fields; it reads all other runs.

## States of a call

| State | Event | Next |
| --- | --- | --- |
| running, not marked | only the caller's side fails before the first word | waiting, marked |
| running, marked | the caller's side fails again | failed |
| running | a failure after the first word, of Allegro's side or of both | failed, as today |
| running or waiting | cancel | cancelled, as today |
| running | the app restarts | failed, as today |
| waiting, marked | the runtime is full | waiting, still marked |
