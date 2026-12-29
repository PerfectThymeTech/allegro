# Data Model: Console v2 · Judges: turn-taking check

| Record | Field | Meaning |
| --- | --- | --- |
| Judge | type `turn_taking` | One more type. `scale` is `pass_fail`, `appliesTo` is `callers` and `channels` is `voice`, always |
| ″ | `answerMs`, `stopMs`, `overlapMs` | The three limits: 2000, 500 and 300 at first; 100 to 30000 in steps of 100 |
| ″ | `restartFails` | Whether starting the sentence again fails; on at first |
| Message of a run or a try | `stretches`, optional | The audible stretches of this part, in order, 1 to 3000 of them, which is more than the longest call can hold. Missing for text and for older calls |
| Stretch | `startedAt`, `stoppedAt`, `words` | When it was audible, in UTC, and how many words of the part came before it |
| Result | `cause` | New value `no_times`: the call is older than the check. Only with `not_applicable` |

The stored message is the only record with a new field. The slowest answer isn't stored.

Integrity: stretches exist only with the start and stop of the part. The first one starts and the last one stops with the part, the first one has no words before it, they don't overlap, and the number of words never falls and never exceeds the words of the part. A judge with another scale, channel or kind of conversation is refused. A result stays with the version of the judge that made it.

Transition: nothing is migrated. A missing field keeps its exact form, so judges, calls and results from before stay valid and unchanged. Older calls get no times later. Every voice call of a run or a try gets the field from now on, with or without the check, so an older image can't read any of these calls. It can't read the other new values either, as described under *Recovery* in the [plan](plan.md).

## Kept and deleted

Times and numbers of words expire with their message, and results with the run. No sound is stored and no
word a second time. Audit records and logs hold what they hold today: IDs, versions and counts.
