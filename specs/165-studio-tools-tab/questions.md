---
feature: 165-studio-tools-tab
gate: clarify
round: 1
status: answered
presentation_id: P165-C1
---

# Open questions: clarify round 1

Presentation ID: **P165-C1**, for the [specification](spec.md) at `b79cd8c1`.
Answer in one comment on the pull request, for example:

`@copilot P165-C1 Q1: A, Q2: A, Q3: A, Q4: A, Q5: A`

`Q2: yes` accepts the recommendation. Questions you leave out stay open. To
postpone one, write `defer Qn: <reason>`. You can also answer in a live agent
session. These answers don't approve the implementation.

All five are answered under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and recorded in the [spec](spec.md#clarifications).

## Ready

## Q1: Layout and reading order

**Question:** Should the Tools tab be laid out like the picture, with each tool opening in place and the add and manage controls below the list? (FR-001, FR-004, FR-006)

Why it matters: The picture shows only closed rows, so the open row and the two controls need your confirmation.

**Recommended:** Option A: It matches the picture, and the agent's own tools come first.

| Option | Description |
| --- | --- |
| A | As pictured: a row shows icon, name, "read only" and connection, with its state at the right. It opens in place to show actions, constraints and Remove. Below the list: Add a reviewed tool, the note, Manage tools and connections. Read in that order. |
| B | The same rows, but Add a reviewed tool and Manage tools and connections sit above the list, so they stay in reach when an agent has many tools. |

Depends on: none. Covers: [FR-001, FR-004, FR-006](spec.md#functional-requirements).
Scope: Tools tab layout and reading order in the v2 inspector, wide and narrow.
Premises: The issue's picture shows closed rows and the note about reviewed tools only; The inspector's header, tabs and last published line come from #150.
Consequences: Sets the visual decision that the plan and the implementation follow.

**Answer:** A, as in the picture. A row opens in place, and the two controls are below the list. Decided by Copilot under the standing
instruction, not personally by @marvinbuss ([comment](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)).

## Q2: Diagram

**Question:** Does this feature need its own diagram in the guides? (FR-010)

Why it matters: The plan must record whether a diagram is required.

**Recommended:** Option A: The four states and their order fit in a short table.

| Option | Description |
| --- | --- |
| A | No. Update the text of the two guides. |
| B | Yes. Add a small diagram of how a tool's state is decided. |

Depends on: none. Covers: [FR-010](spec.md#functional-requirements).
Scope: Documentation of the Tools tab.
Premises: The change adds a tab, a dialog and one server read; The issue names two guides to update.
Consequences: A required diagram is reviewed and maintained with the guides.

**Answer:** A, no diagram. A short table of the four states in the guide. Decided by Copilot under the standing
instruction, not personally by @marvinbuss ([comment](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)).

## Q3: Adding a tool that isn't configured yet

**Question:** When an editor adds a reviewed tool that isn't in the configuration yet, should it also be turned on? (FR-006)

Why it matters: Today such a tool starts turned off. Calls fail until someone turns it on, and publishing it while it is off blocks it for good (#338).

**Recommended:** Option A: The editor adds the tool to use it, it is reviewed and read-only, and nothing goes live before publishing. It also avoids the permanent block.

| Option | Description |
| --- | --- |
| A | Yes, turn it on in the same step. A tool or connection that is already configured but off stays off and shows Off. |
| B | No, add it turned off as today. The open row says to turn it on in Manage tools and connections before publishing, because publishing it while off blocks it for good. |

Depends on: none. Covers: [FR-006](spec.md#functional-requirements).
Scope: Adding a reviewed tool to an agent when the configuration doesn't contain the tool.
Premises: Today's add rule adds the tool turned off; Publishing a turned-off tool blocks it permanently until #338 is done; No other agent can use a tool that isn't in the configuration.
Consequences: Decides whether Add gives a working tool or needs a second step in the dialog.

**Answer:** A, turn it on in the same step, in the draft. What is configured but off stays off and shows Off. Decided by Copilot under the standing
instruction, not personally by @marvinbuss ([comment](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)).

## Q4: Partly blocked tools

**Question:** Should a tool show Blocked when only some of its permitted actions are blocked? (FR-002)

Why it matters: The permission record blocks an agent's use of a tool per action, so one action can fail while another works.

**Recommended:** Option A: Some calls will fail, and the editor should see that without opening the row.

| Option | Description |
| --- | --- |
| A | Yes. Show Blocked, and name the blocked actions in the open row. |
| B | Only when all permitted actions are blocked. Otherwise show the next state and mark the blocked actions in the open row. |

Depends on: none. Covers: [FR-002](spec.md#functional-requirements).
Scope: State of a row whose permitted actions are only partly blocked.
Premises: The permission record lists blocked assignments per agent, tool and action; The issue defines one state per row.
Consequences: Decides whether a partly working tool looks blocked or reviewed.

**Answer:** A, Blocked as soon as one permitted action is blocked, and the open row names it. Decided by Copilot under the standing
instruction, not personally by @marvinbuss ([comment](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)).

## Q5: Inspector with nothing selected

**Question:** Should the dialog also be reachable when no agent is selected? (FR-010)

Why it matters: Today the inspector shows the Tools section when nothing is selected, and narrow windows have a Tools button for it. Both lose their content.

**Recommended:** Option A: Editors can still manage tools without picking an agent first, as today.

| Option | Description |
| --- | --- |
| A | Yes. The empty inspector shows a short hint and Manage tools and connections. The narrow-window Tools button opens the dialog directly. |
| B | No. The empty inspector shows only the hint, the narrow-window button goes away, and the dialog opens from an agent's Tools tab. |

Depends on: none. Covers: [FR-010](spec.md#functional-requirements).
Scope: Inspector and narrow-window Tools button when nothing is selected in the v2 Studio.
Premises: The Tools section leaves the v2 Studio; Today tools can be managed without selecting an agent.
Consequences: Decides what fills the empty inspector and whether the narrow-window button stays.

**Answer:** A, also reachable without a selection and on narrow windows. Decided by Copilot under the standing
instruction, not personally by @marvinbuss ([comment](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)).

## Blocked

None.

## Settled

None.

## Presentation record

```json
{"gate": "clarify", "revision": "b79cd8c1", "presentation_id": "P165-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}
```
