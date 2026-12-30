# Data

No stored field, format or table changes. The reason for the end of a silent call stays
`inactivity`, and the question is part of the transcript like every sentence of Allegro.

In memory only, per call, until the call ends:

| Value | Set | Cleared |
| --- | --- | --- |
| Question asked | Just before the question is sent, also if sending fails | When the caller speaks |
| Allegro's words since the caller last spoke, and when each piece began | With each piece of Allegro's words | The pieces that began before the caller's words ended, when the caller speaks; all of them on a new connection of the voice model or at the end of the call |
| Quiet since | When both sides became quiet | When Allegro speaks or works |

The idle limit in the shared store is renewed more often in a silent call: once with the
question, once after it was spoken, and about every 27 seconds during a requested moment
with a limit of 30 seconds.

The log event `test.idle.question` has an outcome, a reason from a closed list (`asked`,
`unavailable`) and `moment` as true or false. It has no words.
