# Data Model: response time and trend

One optional object is added to the stored run, `Run.figures`. It is missing in runs that aren't on the
Quality page, that didn't finish, or that finished before this feature.

| Field | Type | Meaning |
| --- | --- | --- |
| `passRate` | whole number from 0 to 100, or null | The pass rate as the page shows it. Null if no conversation counts |
| `responseMs` | whole number of milliseconds, or null | 95 % of the voice turns are faster. Null with fewer than 20 voice turns |
| `voiceTurns` | whole number | The voice turns that count |

It holds no words, names or IDs. It is stored in the same write as `judgedAt` and never changes. It
expires with the run after 30 days.

Integrity: the object exists only in a finished Quality run that is scored. `responseMs` has a value exactly when `voiceTurns` is at least 20. A record that breaks this counts as damaged, like every other stored run.

Transition: nothing is migrated. Stored runs stay valid and unchanged, because the object is left out when it is missing. An older image can't read a run that has it, as described under *Recovery* in the [plan](plan.md).
