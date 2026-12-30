# Data

No stored field, format or table changes. The reason for the end of a silent call stays
`inactivity`, and the question is part of the transcript like every sentence of Allegro.

In memory only, per call, until the call ends:

| Value | Set | Cleared |
| --- | --- | --- |
| Question asked | When the question is sent, or sending it failed | When the caller speaks |
| Allegro's words since the caller last spoke, and when the first of them began | With each piece of Allegro's words | When the caller speaks after that beginning, or on a new connection of the voice model |
| Quiet since | When both sides became quiet | When Allegro speaks or works |

The idle limit in the shared store is renewed more often in a silent call: once with the
question, once after it was spoken, and about every 27 seconds during a requested moment
with a limit of 30 seconds.

The log event `test.idle.question` has an outcome, a reason from a closed list (`asked`,
`unavailable`) and `moment` as true or false. It has no words.
