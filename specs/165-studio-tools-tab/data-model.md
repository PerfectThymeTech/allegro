# Data — #165

Nothing new is stored. Edits change the same draft fields as today.

## Blocks

Read from the existing permission record, for one agent.

| Field | Source and rule |
| --- | --- |
| `toolIds` | `disabledToolIds` |
| `connectionIds` | `disabledConnectionIds` |
| `assignments` | `toolId` and `actionName` of the `revokedAssignments` with this agent's `agentId` |

## Row

One for each entry in the agent's `capabilityAssignments`, in that order.

| Field | Rule |
| --- | --- |
| `name` | The configured tool's name, or its identifier when the tool is missing |
| `connection` | The configured connection's name, or its identifier when it is missing; empty without one |
| `state` | See below |
| `actions` | The actions the editor can choose today, plus permitted ones that are no longer reviewed. Each says whether it is permitted, blocked or no longer reviewed; the last kind can't be changed |
| `published` | Whether the loaded revision has an assignment of this tool to this agent. Always true while a saved personal draft changes the agent, because the loaded draft can then lack it |

The first that applies is the `state`:

| State | When |
| --- | --- |
| State unknown | The blocks couldn't be read. "Checking" while they load |
| Blocked | The tool or its connection is in the blocks, or at least one permitted action is |
| Not reviewed | The tool or its connection is missing or differs from the reviewed catalog; a permitted action isn't reviewed or isn't in the connection's own list; the server doesn't know the destination that a call uses; the constraints or a reviewed input schema aren't valid; or the reviews leave no output that a call may return |
| Off | The tool or its connection is turned off |
| Reviewed | Otherwise |

A disabled agent or community doesn't change the state. The state combines the draft
with today's permission record. What publishing would block isn't part of it: the
warning says that. The state also doesn't say whether a given input meets the
constraints or the reviewed input schemas, because each call checks that. Constraints
that no input can meet, also because an internal reference leads nowhere, can
therefore show Reviewed.

## Tab

| Field | Rule |
| --- | --- |
| `openRow` | One at most; closed when the selection changes |
| `pendingTool` | A chosen tool with several actions, until its first action is chosen. Not in the draft; dropped when the selection changes |
| `limit` | At most 128 permitted actions for each agent, counted as publishing does. A tool that isn't configured yet also needs room among the at most 256 tools of the configuration |
| `constraints` | A JSON object of at most 4096 bytes, as today, that in v2 is also a valid schema by the check that a call uses |
