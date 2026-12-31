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
| `optional` | Yes, so it is left out of a request to the model that would be too large |

It exists if all of these hold: the community and its entry agent are enabled, the entry agent is an ordinary
agent of this community, and it isn't the agent itself. It is the last entry of the list.

If an arrow leads to the entry agent, there is only the arrow's entry. It keeps its place and is never left out,
and its description also ends with the sentence of R2.

## A request that was passed on

One new mark in the running request, `WorkItem.passed_on`: an ordinary agent handed it over. It starts as no, an
applied handover from an ordinary agent sets it, and it ends with the request. While it is set, each step up to
step 6 gets the fixed sentence of design step 3, except at Goodbye.

A request is **handed on** when any handover was applied in it, also one from Routing. The runtime already keeps this.

## What a model step may do

"Steps used" includes the step that starts now.

| Steps used | Request | Handovers | Tools | Told to answer now |
| --- | --- | --- | --- | --- |
| Up to 6 | Any | Yes | Yes | No |
| 7 or 8 | Not handed on | No | Yes, as today | Yes |
| 7 or 8 | Handed on | No | No | Yes |

The updates that an agent can send while it works in text count as tools here. Routing follows the same table. If
it answers at step 7 or 8, the community of a transfer that isn't finished is forgotten. Goodbye has no handovers
and tools anyway, and it isn't told anything: it only says goodbye.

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
