# Data Model: An agent knows what the other teams do

Published configurations don't change. One stored field gets one new meaning.

## A handover that is offered

`Destination` in the runtime, worked out for each step and never stored.

| Handover | Text | Choices | Today's version, kept for a large request |
| --- | --- | --- | --- |
| Ordinary agent to Routing | Design step 1 | The communities as today, and a flag for `not sure` | Names only, without `not sure` |
| Ordinary agent to a connected community | Design step 1, with this community only | None | The whole routing description |
| All others | As today | None | None, because nothing changes |

## The running transfer through Routing

`pendingDestination` of a stored text conversation, and the same value in memory in a voice conversation.

| Value | Meaning | Routing may hand over to |
| --- | --- | --- |
| Empty | No transfer | Every community and Goodbye, as today |
| ID of another community | The agent named it | Agents of this community, as today |
| ID of the own community, in which the conversation still is | The agent wasn't sure (Q13) | Agents of the communities that the agent could have named |

**When it ends**: Routing hands over, or has to answer in the last step. A question of Routing to the caller doesn't
end it (Q4).

**The communities that the agent could have named**: enabled and routable, with a usable entry agent, not the own
community and not connected to it. They are worked out from the community in which the conversation still is.

Integrity: The own community never is a choice of the agent, so its ID can only mean "not sure", in every revision. It counts only while Routing is active and at least one community that the agent could have named exists in the revision in use. Otherwise it is ignored, like the ID of a community that no longer exists. The model's choice `not sure` itself is never stored in this field.

Transition: No migration. Conversations stored before the change never hold their own community here, so they work as before. If the previous version of the runtime reads the own community, Routing can hand over only to its agents, so the conversation goes back to its own community once. If Routing can't reach the own community, the previous version ignores the value.

## The record of a handover

A "not sure" handover has no target community. Today a named one has it. The path, the outcome and the reason stay as
they are, also for a refused handover.
