# Feature Specification: Console v2 · Agent Studio Handovers tab

**Feature Branch**: `copilot/feature-console-v2-handovers-tab`

**Issue**: #164 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-26

**Status**: Draft

**Observed**: An agent can hand a caller to colleagues, to connected
communities, through Routing and to Goodbye. These are spread over three forms,
and no page shows the full list for one agent.

**Expected**: In the v2 Studio, the Handovers tab lists everyone the selected
agent can hand over to and why. Editors add and remove the handovers they
control there, and fixed ones are shown as locked.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 Studio, the Handovers tab lists every handover of the selected agent with its reason, marks those that callers aren't offered, and lets editors add and remove the ones they control.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #164 changes a tab that editors use."},
    "intentChanged": {"value": "yes", "fact": "The tab lists the agent's own handovers of every kind instead of only its links with colleagues in both directions."},
    "interaction": {"value": "yes", "fact": "New rows, locked rows, a filtered list of targets and a confirmation dialog."},
    "interface": {"value": "no", "fact": "The tab uses the editor's existing session actions; no endpoint or contract changes."},
    "data": {"value": "no", "fact": "Handovers, community connections and the routable setting are stored as today; a connection still belongs to a community."},
    "access": {"value": "no", "fact": "Same editor role, checked on the server for every read and change as today."},
    "security": {"value": "no", "fact": "Same sign-in, session boundary and rules; the call runtime is unchanged."},
    "privacy": {"value": "no", "fact": "Shows names and descriptions that editors already see in the Studio; logs hold identifiers and rule names only."},
    "breaking": {"value": "no", "fact": "Today's page keeps its forms and the v2 shell is off by default."},
    "destructive": {"value": "no", "fact": "Removals change only the unsaved draft until the editor saves or publishes."},
    "irreversible": {"value": "no", "fact": "A removed handover can be added again, and the tab can be reverted without data changes."}
  }
}
```

Acceptance scenarios: rows for each kind of agent; targets and communities that aren't offered; adding and removing colleagues, connections and Routing's communities; refused changes and the limit; comparison with the call runtime; denied users; keyboard use.

## Clarifications

### Session 2026-12-26

Copilot decided these answers (P164-C1) under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and they were posted from his account. They aren't his personal decisions.

- Q: How is an ordinary agent's tab structured? → A: One flat list: colleagues, connected communities, the locked Routing row, locked Goodbye, then **Add a handover target**. A row that isn't offered stays in its place and says why ([Q1](https://github.com/PerfectThymeTech/allegro/pull/405#issuecomment-8104048981)).
- Q: Does this feature need a new diagram? → A: No. The rules don't change; describe the tab in the two guides ([Q2](https://github.com/PerfectThymeTech/allegro/pull/405#issuecomment-8104048981)).
- Q: Does a dialog come before a community is removed from Routing's list? → A: Yes. This removal reaches further than a connection, which already gets one ([Q3](https://github.com/PerfectThymeTech/allegro/pull/405#issuecomment-8104048981)).
- Q: How is Welcome's handover to Routing shown? → A: Locked, with "Happens automatically after the greeting", and not counted as offered. The runtime stays as it is ([Q4](https://github.com/PerfectThymeTech/allegro/pull/405#issuecomment-8104048981)).
- Q: What does removing something and adding it again lead to? → A: The same draft as before ([same comment](https://github.com/PerfectThymeTech/allegro/pull/405#issuecomment-8104048981)).
- Q: Does that still hold after the removal was saved or published? → A: Yes, in the same browser session, because the tab remembers what was removed beside the unsaved changes. Nothing extra is stored, so in a later session adding the target again creates a new handover with the same effect for callers (agent decision Q5).

Visual decision: One flat list with the add control below it, as in the image (P164-C1 Q1 A, [answer](https://github.com/PerfectThymeTech/allegro/pull/405#issuecomment-8104048981)). Reading order: any notice that nothing is offered, colleagues, connected communities, Routing, Goodbye, Add a handover target.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See every handover and why it exists (Priority: P1)

An editor selects an agent and sees everyone it can hand over to.

**Why this priority**: No page shows this today, and the other stories build on
the list.

**Independent Test**: Select an ordinary agent with every kind of handover, then
Routing, Welcome and Goodbye, and compare the rows with the call runtime.

1. **Given** an ordinary agent, **Then** the tab lists its colleagues with a
   handover, the connected communities with their entry agents, Routing with the
   communities it can reach from here, and Goodbye. Each row says why it is
   there. Routing and Goodbye say that they are locked and can't be removed.
2. **Given** a disabled target, **Then** its row says so and that it isn't
   offered to callers.
3. **Given** the agent's own community is disabled, **Then** the tab says that
   none of its handovers is offered.
4. **Given** Welcome, **Then** the tab shows only the locked handover to
   Routing, which "Happens automatically after the greeting".
   **Given** Goodbye, **Then** it says that Goodbye hands over to no one.
5. **Given** a published revision, **Then** the handovers shown as offered are
   the same ones the call runtime offers for that agent. For Welcome and
   Goodbye that is none.
6. **Given** a user without the editor role, **Then** no handover data is
   returned.

### User Story 2 - Add or remove a colleague (Priority: P1)

An editor changes which colleagues in the same community the agent can hand
over to.

**Why this priority**: This is the most frequent handover change.

**Independent Test**: With the keyboard only, add a colleague through the
filter, then remove it.

1. **Given** **Add a handover target**, **Then** a list with a filter offers
   only allowed targets in two groups, **Same community** and **Other
   communities**.
2. **Given** a colleague is chosen, **Then** its row appears and the change joins
   the unsaved changes.
3. **Given** a handover to a colleague, **When** it is removed, **Then** the row
   disappears and the focus moves to the next row. Adding it again leads back to
   the same draft.
4. **Given** a rule refuses a change, **Then** its message is shown in the tab
   and nothing changes.
5. **Given** the limit of 1,000 is reached, **Then** adding is disabled and says
   why.

### User Story 3 - Connect the agent's community (Priority: P2)

An editor connects the agent's community to another one, knowing that every
agent of the community gets that handover.

**Why this priority**: The change is less frequent and reaches more agents.

**Independent Test**: Add a connection from one agent, see it on a colleague,
and remove it there.

1. **Given** the group **Other communities**, **Then** it says that the
   connection applies to every agent of the community.
2. **Given** a community is chosen, **Then** every agent of the community lists
   the connection.
3. **Given** a connected community, **When** it is removed, **Then** a dialog
   first says that every agent of the community loses this handover. Cancelling
   changes nothing.

### User Story 4 - Choose where Routing leads (Priority: P2)

An editor selects Routing and chooses which communities it routes to.

**Why this priority**: The same setting already exists on each community.

**Independent Test**: Remove a community from Routing's list and add it again.

1. **Given** Routing, **Then** the tab lists the communities it routes to with
   their entry agents, and Goodbye as locked.
2. **Given** a listed community, **When** it is removed, **Then** a dialog first
   says that Routing no longer leads callers to this community. Cancelling
   changes nothing.
3. **Given** communities that Routing doesn't route to, **Then** they can be
   added from a list with a filter.

### Edge Cases

- A disabled agent has no offered handovers. The tab says so, as for a disabled
  community.
- A connected or routed community isn't offered when it is disabled or when its
  entry agent is missing, disabled or in another community. Its row says which.
- When Routing can reach no other community from here, its row stays, says so
  and isn't marked as offered. A connected community isn't listed under Routing,
  even when its connection isn't offered.
- After removing the last removable row the focus moves to the next row even if
  that one is locked. Without a next row it moves to the one before, and without
  any row to **Add a handover target**.
- When no target is left or the filter matches nothing, the list says so.
- A target that was deleted or linked in the meantime is refused with a message,
  and the rows show the current draft.
- At the limit, communities can still be added to Routing, because that is a
  setting of the community and doesn't count.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Rows**: List the handovers from the selected agent, by kind of agent
  as in stories 1 and 4. Each row names the target and the reason: same
  community, connected community, Routing or default. Connected and routed
  communities also name their entry agent.
- **FR-002 Offered**: Mark a handover that callers aren't offered, with the
  reason in words. For every published revision the offered rows equal what the
  call runtime offers for that agent, including the communities that Routing
  reaches from there.
- **FR-003 Locked**: Say in text, not only with an icon, that Routing and
  Goodbye are locked and can't be removed. Welcome's row to Routing also says
  that it happens automatically after the greeting, and isn't marked as offered.
- **FR-004 Colleagues**: Add and remove handovers to colleagues for the selected
  agent only, without a dialog on removal.
- **FR-005 Connections**: Add and remove connections for the agent's community.
  Say before adding, and in a dialog before removing, that every agent of the
  community is affected.
- **FR-006 Routing**: For Routing, add and remove the communities it routes to.
  Before removing, say in a dialog that Routing no longer leads callers there.
- **FR-007 Adding**: Offer only targets that today's rules allow, in one list
  with a filter and the groups **Same community** and **Other communities**.
  Label disabled targets.
- **FR-008 Refusals and limit**: Show a refusal in the tab and leave the draft
  unchanged. When handovers and connections together reach 1,000, disable adding
  them with the reason, and refuse an attempt that arrives anyway.
- **FR-009 Rules and access**: The server checks the editor role on every read
  and change and applies today's rules. Add no rules. Logs hold identifiers and
  rule names, never descriptions.
- **FR-010 Count**: The header's handover label counts the rows the editor can
  remove, whether offered or not. It leaves out Routing and Goodbye.
- **FR-011 Unsaved changes**: Changes join the draft and are compared with the
  loaded revision, as #150 does. The header's "Changed in draft" label keeps
  #150's meaning: the agent's own settings and tools, not its handovers.
  Removing a target in the tab and adding it again in the same browser session
  leads back to the same draft, also after a save.
- **FR-012 Accessibility**: Everything works by keyboard and in both themes,
  also in the narrow drawer, and meets WCAG 2.2 AA. The list, its filter, groups
  and dialog have accessible names, and changes are announced.
- **FR-013 Boundaries**: Only the v2 Studio changes. Today's page keeps its
  forms, and the call runtime stays as it is.

### Key Entities

- **Handover row**: One target of the selected agent: its kind, name, entry
  agent, reason, whether callers are offered it and why not, and whether the
  editor can remove it. It is derived from the draft and never stored.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For every agent in a shared set of example configurations, the
  offered rows and the call runtime's answer are identical. The set covers each
  kind of agent, disabled agents and communities, and unusable entry agents.
- **SC-002**: An editor can see and change every handover of one agent without
  leaving its tab.
- **SC-003**: No refused change alters the draft, and no request from a
  non-editor returns or changes handovers.
- **SC-004**: One keyboard-only journey that filters, adds and removes passes in
  both themes and in the narrow drawer.

## Assumptions

- #150 is in the code and provides the inspector, its tabs and the header label.
- Handovers from colleagues *to* the selected agent leave this tab, because the
  issue asks for the agent's own list. They are shown on the colleague's tab and
  on the canvas. The count follows, as #150 ties it to this tab.
- After a target is added the list closes and the focus moves to the new row.
- Out of scope: the header's other content and other tabs (#150, #163, #165), a
  community's Connections tab (#150), the Add menu and warnings bar (#151), the
  canvas (#136), draft storage (#129) and Undo.
- The issue's text wins over its image, whose names are examples.
- Merging activates nothing: the v2 shell stays off by default.
