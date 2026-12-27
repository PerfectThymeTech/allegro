# Data model: Test Lab replay and compare

Nothing here is stored. Everything is on the page and gone after a reload.

## Caller turn (`LabTurns`, shared by both conversations)

| Field | Rule |
| --- | --- |
| number | Its place, starting at 1. The greeting has none |
| words | New: all of the caller's rows before an answer, in order. For voice, the text that was understood |
| answers | The rows of the agent up to the next turn, already formatted |
| timing | As in #141, or nothing |
| failed | New: the turn ended with an error |

## Replay

| Field | Rule |
| --- | --- |
| version | Always named: a published id, or "my draft" |
| turns | The words of the first 20 caller turns, fixed when the replay starts |
| place | The turn that is waiting for its answer |

States: connecting → running → finished, stopped or ended early. A replay that can't
start leaves no comparison: the page says why, and the session is as it was. Only one
replay exists at a time, and a new one replaces the last comparison.

## Row of the comparison (result of the pairing function)

| Field | Rule |
| --- | --- |
| number, words | From the original |
| original, replay | Agents, tools and answers of each side. A voice answer without an agent says so |
| state of the replay | Waiting, answered, failed, stopped, too long, or not replayed |
| differs | Agents, tools, both or none, by sets of ids |
| compared | Yes only if both sides have timing that is neither interrupted nor shortened, and neither failed |

There is one row for each of the first 20 caller turns from the start of the replay, so a
stop or a failure never changes the number of rows. The turn that was waiting when the
replay was stopped says that it was stopped, and the turns after it "Not replayed". A turn that failed in the original
keeps its row and is replayed too.

Integrity: rows are matched by number only. An answer belongs to the turn that was
waiting, by the message id of #141.

## What each role receives

As in #347 and #141: a tester without the editor role is offered no draft and sees
"Agent" and "Tool". The marks are the same for every role.
