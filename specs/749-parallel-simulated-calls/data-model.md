# Data model: A test run holds two simulated calls at the same time

One optional fact is added to a stored run (`Run`).

| Field | Type | Meaning |
| --- | --- | --- |
| `callsAtOnce` | whole number from 1, left out when unknown | How many calls its starter chose to hold at the same time. Only for a Quality run with calls. |

Integrity: The server sets the field once when the run starts, from 1 to the highest number that the app allows, and never changes it. A run without calls, or one that isn't from Quality, can't have it. A run never has more running calls than this number, which is checked in the same write that marks a call as running.

Transition: No migration is needed. Stored runs have no such field and count as one call at a time. An image from before this change can't read a run that has the field, because stored records allow no unknown fields. That is every Quality run with calls that started after the update; all other runs stay readable for it.

The model allows more than the app offers, so runs stay readable if the highest number changes later.

Nothing else is stored. The load line exists only in the log.

## Calls at the same time

| State of the run | What may start |
| --- | --- |
| a text conversation waits | no call, as today |
| fewer calls run than chosen, and a place is free | the next waiting call |
| as many calls run as chosen | nothing until one ends |
| the runtime is full | the call goes back to waiting, the other one goes on |
| cancelled | nothing; all running calls end |
| the app restarts | running calls become errors, waiting ones go on |
