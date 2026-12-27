# Data Model: Console v2 · Simulated callers: try one text conversation

Documents use camel case. Container `evaluation-records`, partition `/bucket`, as in #126.

## Run of a try

The format of a run, with these differences:

| Field | Meaning |
| --- | --- |
| `id` | `try-<number>`. Dataset runs keep `run-<number>` |
| `recordType` | `evaluation-try-v1`. Dataset runs keep `evaluation-run-v1` |
| `number` | from the same counter as all runs |
| `state` | `active` from the start, then `finished`, `cancelled` (by hand) or `stopped` (another live version) |
| `datasets`, `judges` | empty and missing |
| `items` | exactly one |

Its item has `simulatedCaller` with the caller's ID and version instead of dataset, version and case.
The existing field `caller` stays the technical caller.

| New field of the item | Meaning |
| --- | --- |
| `messages` | how many messages are stored; the next one gets this position |
| `ending` | `goal_reached`, `gave_up`, `turn_limit`, `minute_limit` or `ended_by_agents`. Only with the state `finished` |
| `reason` | as today for `failed`, plus `caller_failed` for an unusable message of the caller |

New fields are left out of dataset runs, so their documents don't change.

## Message, new

`evaluation-message-v1` in the partition `runs`, where the run itself is, only ever created. The answers of
dataset runs have a partition for each run, which a batch with the run can't reach. Its ID is made of run,
item and position.

| Field | Meaning |
| --- | --- |
| `run`, `item`, `position` | position counts from 0 in the order of the conversation |
| `turn` | 0 for the greeting |
| `speaker` | `caller` or `agent` |
| `agentName` | only for an agent, as named in the tested version |
| `text`, `at` | text and time |

A message of the caller is stored before it is sent. An agent's messages are stored when its whole
answer is there, one for each agent that wrote in it. The last message of the caller is stored, but not
sent. A message and the new count in its run are written in one batch with the ETag of the run, only
while the run is active, so nothing is stored after the ending.

## Which ending the page shows

| Stored | Shown |
| --- | --- |
| run `cancelled` | Ended by hand |
| run `stopped` | Another version went live |
| item `failed` | Error, with its reason in words |
| item `finished` | the text for its `ending` |

Integrity: a try has one item, and that names a caller; an item names either a case or a caller. `ending` exists exactly for a finished item of a caller. The first stored ending stays, because an ending only changes an active run and each write checks the ETag. A caller has at most one running try, checked in the step that creates the run. Messages can't be overwritten.

Transition: nothing is migrated. Stored dataset runs stay valid and unchanged. An older app ignores tries and messages, because it lists by record type and reads a single run by the ID `run-<number>`. No environment has the evaluation setting, so none has stored runs.

## Kept and deleted

Tries and messages have no expiry yet, as dataset runs (Q4). A run has the starter's name and ID, and the
page shows only the name. The runtime keeps its own copy of the conversation as for every text
conversation. Audit records hold the run, the caller's ID and version, the live version, who and when,
and never a text.
