# Data Model: Console v2 · Simulated callers: runs and results

Documents use camel case. Container `evaluation-records`, partition `/bucket`, as in #126. There is no
new kind of run and no new container.

## Run, extended

Record type `evaluation-run-v1` and ID `run-<number>` stay.

| Field | Change |
| --- | --- |
| `callers` | new and optional: for each caller its ID, version, name and `judges` (ID and version), fixed at the start. Left out when the run has no caller |
| `datasets` | may be empty when `callers` isn't |
| `judges` | unchanged: the judges for dataset cases. Left out when there are none |
| `items` | cases and callers, in any mix |

## Item of a caller, new kind

It has all common fields of an item: `position`, `state`, times, `reason`, the technical `caller` and
`conversationId`. Instead of dataset, version and case it has:

| Field | Meaning |
| --- | --- |
| `simulatedCaller` | ID and version, as in a try |
| `ending` | as in a try, only with the state `finished` |
| `messages` | how many messages are stored, set at the end |
| `reason` | as today, plus `caller_failed` |

## Message, extended

`evaluation-message-v1` of #156, unchanged for tries. For runs, `item` is the position of the item, and
the partition is `run-<number>`, where answers and results are. Messages are only ever created. After a
lost reply, the same message again counts as stored.

## Result, extended

A result names either `case` or `simulatedCaller`. All other fields stay.

## Answer of the counting, not stored

| Part | Fields |
| --- | --- |
| Run | verdict, and how many conversations passed, failed, are errors, have no verdict, are cancelled or open |
| Judge | name, version, can block, threshold, passed, errors, counted, percentage rounded down |
| Caller | passed and ended conversations |
| Conversation | position, caller, how it counts, and the judge that explains it |

Integrity: an item names either a case or a caller, and so does a result. A run has at least one dataset or one caller. Each item of a caller names an entry of `callers` with the same version. `ending` exists exactly for a finished item of a caller. At most one run with callers is open, checked in the step that creates the run. A result is stored once for each judge and item, and messages can't be overwritten. A run counts as scored only when it has ended and each finished item has a result of each of its judges.

Transition: nothing is migrated. New fields are left out of dataset runs, so stored runs stay valid and new ones are written in their exact form. Tries stay as they are. No environment has the evaluation setting, so none has stored runs.

## Kept and deleted

As for dataset runs and tries: no expiry until #273 sets one. A run has the ID and the name of who
started it, and the page shows only the name. The audit record of a start or a cancel holds the run, the
callers' IDs and versions, the live version, who and when, and never a text.
