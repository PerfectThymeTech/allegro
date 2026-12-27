# Data model: Test Lab turn trace

Nothing is stored. Everything below lives in the open page, except the names, which
come from the server as in #142.

## Turn

One row in the conversation after the caller's message or messages.

| Field | Rule |
| --- | --- |
| number | Counts from 1 within the conversation on the page |
| reply id | Text only; set by the first part of the reply or by the event |
| timing | The event of [#125](../125-turn-timing-telemetry/contracts/turn-timing.md), once accepted |

| State | Shown | Changes when |
| --- | --- | --- |
| waiting | Nothing | An event is accepted, or the turn ends without one (FR-008) |
| with timing | Chips and **Show trace** | Never |
| without timing | **Show trace** only | A late text event with its reply id is accepted |

## Accepted event

| Check | Rule |
| --- | --- |
| Session and order | As today: this session, rising sequence |
| Every phase, if there is a total | start + duration ≤ total |
| Text, if there is a total | "reply" ends at the total |
| Voice, if there is a total | "end of turn" + "agents" (if any) + "speech starts" = total |
| Turn | Text: its reply id. Voice: the newest turn, still waiting |

An event for the right turn that fails a number check ends that turn without timing.

## Words for values

| Value | Text |
| --- | --- |
| Handover `applied` | "Routing → Billing Desk" |
| Handover `refused_*` | The same, with "refused" |
| Tool | "Invoice lookup 0.3 s"; "failed" if it didn't complete |
| Voice total | "Audible 1.6 s"; above 2,000 ms also "above the 2.0 s target" |
| Text total | "Reply in 0.9 s" |
| Estimated | "about" before the time |
| Interrupted | "Interrupted", no time |

## Selection

| State | Tab shows | Changes when |
| --- | --- | --- |
| following | The last turn with timing or ended without one; before any, what the tab will show | **Show trace** |
| selected | That turn, marked in the conversation | **Show trace** on another turn, **Show last turn**, or the conversation is cleared |

## Names

| Field | Rule |
| --- | --- |
| `Facts.tools` | Id and name of every tool of the revision; empty without the editor role |
| `AgentNames.tools` | The same for the page, next to `agents` and `revisionId` |
