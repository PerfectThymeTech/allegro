# Data Model: An agent knows what the other teams do

Published configurations don't change. One stored field can hold one new value.

## A handover that is offered

`Destination` in the runtime, worked out for each step and never stored.

| Handover | Text | Choices | Today's version, kept for a large request |
| --- | --- | --- | --- |
| Ordinary agent to Routing | Design step 1 | The communities as today, and a flag for `not_sure` | Names only, without `not_sure` |
| Ordinary agent to a connected community | Design step 1, with this community only | None | The whole routing description |
| All others | As today | None | None, because nothing changes |

## The running transfer through Routing

`pendingDestination` of a stored text conversation, and the same value in memory in a voice conversation.

| Value | Meaning | Routing may hand over to |
| --- | --- | --- |
| Empty | No transfer | Every community and Goodbye, as today |
| ID of a community | The agent named it | Agents of this community, as today |
| `not_sure` | The agent wasn't sure | Agents of the communities that the agent could have named |

**When it ends**: Routing hands over, or has to answer in the last step. A question of Routing to the caller doesn't
end it (Q4).

**The communities that the agent could have named**: enabled and routable, with a usable entry agent, not the own
community and not connected to it. They are worked out from the community in which the conversation still is.

Integrity: A stored `not_sure` counts only while Routing is active and at least one such community exists in the revision in use. Otherwise it is ignored, like the ID of a community that no longer exists. The value fits the existing rules of the field. If a community has the ID `not_sure`, "not sure" isn't offered, and the value always means this community (Q8). Agent Studio creates IDs that start with `community-`, so only an imported configuration can have it.

Transition: No migration. Stored conversations without the new value work as before. If the previous version of the runtime reads `not_sure`, it finds no such community and ignores it, so Routing can then choose freely as at the start of a conversation.

## The record of a handover

A "not sure" handover has no target community. Today a named one has it. The path, the outcome and the reason stay as
they are, also for a refused handover.
