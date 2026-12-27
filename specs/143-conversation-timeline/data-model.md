# Display data

Nothing is stored. The service turns a
[conversation record](../118-conversation-records/data-model.md) into the panel and
returns only these fields to the browser, plus the row key and id of the selected
conversation.

## Panel

| Field | Content |
| --- | --- |
| Start and length | "23:41 · 3 min 12 s" in UTC. The recorded length, without the breaks of a continued text conversation. While running, only the start |
| Channel | "Text", "Voice" or both |
| p50, p95 | The audible times of a voice conversation, for example "840 ms"; "—" for text or without timing |
| Interrupts, Tools | The record's counts, also when single events are missing |
| Entries | The timeline below |

## Entry

An entry has a Time, a Title, a Detail and a Tone (normal, warning or error).

| Event | Title | Detail | Tone |
| --- | --- | --- | --- |
| Start | Started | Channel and revision, "Voice · R12" | Normal |
| Conversation continued | Conversation continued | — | Normal |
| Handover | "Handover to" the community that can be found, otherwise the agent | "From" agent "to" agent | Normal |
| Refused handover | The same, with "refused" | The same | Warning |
| Tool call | The tool's name | "Succeeded" with its duration | Normal |
| Tool call that failed or timed out | The tool's name | "Failed" or "Timed out" with its duration | Error |
| Denied tool call | The tool's name | "Denied" with its duration | Warning |
| Interruption | Interrupted | — | Normal |
| Failed turn | Turn failed | — | Error |
| Missing events | Later events weren't recorded | — | Warning |
| End | Ended | The outcome with the labels of the table | Normal |
| Running | Still running | — | Normal |

The start shows the time of day. The others show the time since the start: "+0:11", from
one hour on "+1:02:11". "Later events weren't recorded" and "Still running" have no time.
Names come from the revision that the conversation started with; what can't be found is
"Unknown agent" or "Unknown tool".

## Panel state

| State | Condition |
| --- | --- |
| Nothing selected | "Select a conversation to see its timeline." No **Copy id** |
| Loading | A selection is being read. No earlier conversation or id is shown |
| Shown | The record was read |
| Gone | "This conversation is no longer available." |
| Unavailable | "Timeline unavailable" with **Retry**; also without the role, then without an id and **Copy id** |

The id reaches the browser with the result of the read, and only if the role check of that
read passed. **Copy id** is then offered, also for a record that is gone or can't be read.
It confirms the copy, or shows the id as text that can be selected. The next read removes
both.

## Log event

`conversations.detail` holds only the outcome (success or failure) and the duration. A
record that is gone was read successfully, so it counts as success.
