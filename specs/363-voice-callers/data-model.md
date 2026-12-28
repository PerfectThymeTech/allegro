# Data Model: Console v2 · Simulated callers: voice callers

A voice call is stored as a try of #156: the same container, IDs, states, endings and rules. Only
these optional fields are new.

| Record | New field | Meaning |
| --- | --- | --- |
| Item of a try | `channel` | `voice` for a call. Missing for text |
| Message | `startedAt`, `stoppedAt` | when its speaker started and stopped to speak, in UTC with milliseconds. Both or neither. Missing for text |

A message of a call is one part. It is stored once, when it is finished, and `at` equals `startedAt`.
`position` counts finished parts, so the page sorts a call by `startedAt`. `turn` is 0 for the
greeting. A part of the caller that starts before the agent's part stops is an interruption.

Integrity: `stoppedAt` is after `startedAt`. A message is written in one batch with its run, only while the run is active, so nothing follows an ending. A part that the end cuts isn't stored (Q5); a goodbye that was played to its end is (Q18). The times come from the played sound and are exact. The words at the edge of an interrupted part can be a few words off (Q15), so #155 and #374 use the times. The app counts turns: each time the caller speaks is one, except its last words (Q9).

Transition: nothing is migrated. Stored tries stay valid and unchanged, because missing fields mean text. After a rollback, an older image can't read a stored voice call: the page of its caller says that the conversation can't be loaded, and the sweep logs a failure for a call that hadn't ended. Everything else stays readable. `int` has the first stored calls, with made-up data only.

## Kept and deleted

With evaluation switched on through Terraform, the transcript and the times expire after 30 days, as
for tries (#482). Removing older calls stays a condition for giving other people access (#273). The
sound is never stored: it is only in memory, at most one second for each side and listener. The
runtime keeps its own record of Allegro's side with the origin `simulated_caller`, as for every
voice conversation, and none of the caller's side. Audit records hold the run, the caller's version,
who and when.
