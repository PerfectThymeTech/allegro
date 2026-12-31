# Data Model: An agent can return to its own team

Nothing is stored, and no published configuration changes. Two things are worked out while a request runs.

## The way back

One `Destination` in the list of handovers of an ordinary agent, worked out from the published configuration.

| Field of `Destination` | Value |
| --- | --- |
| `path` | `peer` |
| `agent_id` | The entry agent of the agent's own community |
| `community_id` | The own community |
| `description` | The entry agent's description or name, then the sentence of R2; at most 1,000 characters |
| `optional` | No, it is never left out for size |

It exists if all of these hold: the community and its entry agent are enabled, the entry agent is an ordinary
agent of this community, and it isn't the agent itself. An arrow to it doesn't add a second entry.

## The agents that had a request

`WorkItem.agents`, a new list in the running request: the ordinary agents that had it, in order. It starts with the
agent that has the request first, if that is an ordinary one, and grows with each applied handover to an
ordinary agent. It ends with the request.

- **Handed on**: a handover was applied in this request, also one from Routing.
- **Came back**: an agent is in the list twice.

## What a model step may do

"Steps used" includes the step that starts now.

| Steps used | Request | Handovers | Tools | Told to answer now |
| --- | --- | --- | --- | --- |
| Up to 6 | Didn't come back, or more than 40 % of the time is left | Yes | Yes | No |
| Up to 6 | Came back, and at most 40 % of the time is left | No | No | Yes |
| 7 or 8 | Not handed on | No | Yes, as today | Yes |
| 7 or 8 | Handed on | No | No | Yes |

The updates that an agent can send while it works in text count as tools here. Routing follows the same table.
Goodbye has no handovers and tools anyway, and it isn't told anything: it only says goodbye.

A step in which another ordinary agent already had the request also gets the text of design step 3, in every
row of the table.

## The row in the Handovers tab

| Field | Value |
| --- | --- |
| Kind | `peer` |
| Name | The entry agent's name, or "Entry agent" if it is missing |
| Reason | "Entry agent of this community" |
| Item to remove | None, so the row is locked |
| Not offered because | "This agent is disabled", "This agent is in another community" or "The entry agent is missing" |

There is no such row for the entry agent itself, or if an arrow to the entry agent has a row. If the selected
agent or its community is disabled, the row says so like all others.
