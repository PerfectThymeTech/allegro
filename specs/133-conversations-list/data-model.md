# Display data

Nothing is stored. The service turns
[conversation records](../118-conversation-records/data-model.md) into rows and returns
only these fields to the browser.

## Row

| Field | Content |
| --- | --- |
| Start | Start time in UTC |
| Channel | "Text" or "Voice" |
| Length | The recorded `lengthSeconds`, which leaves out the breaks of a reopened text conversation; "—" while running |
| Agents | The last two names, the last one emphasized, and all names in order for the tooltip and screen reader |
| Agents incomplete | Whether the record couldn't keep all handovers |
| Outcome | "Running", or the label of the recorded outcome |

Outcome labels: Error, Tool timeout, Ended at routing, Caller left, Resolved and
Unresolved. An outcome without a label, such as the later "Advisor" (#171), shows as
"Other".

**Agents that took part** are the first agent, then every agent that a completed handover
reached. The record's current agent always comes last, because an incomplete record can
lack the last handovers. An agent that returns counts once, at its latest position.
Welcome and Goodbye, known by their role, are left out of the last two unless nobody else
took part. The names come from the revision that the conversation
started with; anything else is "Unknown agent".

## Filter

| Filter | Choices |
| --- | --- |
| Channel | Text, voice |
| Outcome | The six labels above |
| Community | Communities of the published revision |
| Revision | The newest 100 revisions by number |
| Time | Last hour, 24 hours (default), 7 days, 30 days |
| Search | One agent or tool of the published revision, or one complete conversation id |

Filters stay in the page state of the browser tab and end with the session. A chosen
option stays selectable when a newer revision no longer has it. While an id is searched,
the reads use only the id and the last 30 days.

## Page state

| State | Condition |
| --- | --- |
| Loading | The first rows aren't there yet |
| Rows | Rows are shown. The number reads "…" until it arrives and "Number unavailable" with **Retry** if it fails |
| May be incomplete | The list or the number says so. The number reads "At least N", with a note |
| Limit | 1,000 rows are shown and more match |
| No conversations yet | No rows, and none in the last 30 days |
| No match | No rows, but some in the last 30 days |
| Unavailable | The rows can't be read, or the record client isn't there |

If **Show 50 more** fails, the rows stay and the button tries again for the same period.
**Retry** loads everything again for a new period.

## Log event

`conversations.read` holds the outcome (success or failure), the duration, the number of
rows and the names of the filters used, such as `outcome` and `agent`. It never holds
their values.
