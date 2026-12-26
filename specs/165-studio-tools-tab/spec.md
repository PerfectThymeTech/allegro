# Feature Specification: Console v2 · Agent Studio Tools tab

**Feature Branch**: `copilot/feature-console-v2-tools-tab`

**Issue**: #165 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-26

**Status**: Draft

**Observed**: An editor turns tools on for an agent in one place and manages the
tools and their connections in a separate long section. Nothing shows which
tools an agent has and whether its calls will work.

**Expected**: In the v2 shell, the inspector's Tools tab has one row per tool of
the selected agent with its state. Tools and connections are managed in a dialog.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 Studio, the Tools tab lists the selected agent's tools with their state and lets an editor add, limit and remove them; a dialog manages the reviewed tools and connections.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #165 changes the inspector that editors use."},
    "intentChanged": {"value": "yes", "fact": "A list of all configured tools becomes a list of the agent's own tools with a state, and the Tools section becomes a dialog."},
    "interaction": {"value": "yes", "fact": "New rows, states, add list, removal and dialog, with keyboard and focus behavior."},
    "interface": {"value": "yes", "fact": "The v2 page gets one new server read: which tools, connections and assignments the permission record blocks."},
    "data": {"value": "no", "fact": "No stored schema or write changes; tools and assignments are saved as today."},
    "access": {"value": "yes", "fact": "Editors can see identifiers from the permission record that no page shows today. The server checks the editor role for every read."},
    "security": {"value": "yes", "fact": "The page reads the security permission record. It never changes it, and calls are still decided by the existing policy."},
    "privacy": {"value": "no", "fact": "Tool, connection, agent and action identifiers only; no personal data."},
    "breaking": {"value": "no", "fact": "Today's page keeps its section and existing endpoints do not change."},
    "destructive": {"value": "no", "fact": "Edits stay unsaved until the editor saves or publishes, as today."},
    "irreversible": {"value": "no", "fact": "The lasting block after publishing exists today (#338) and is unchanged; the tab now warns about it. The v2 shell is off by default."}
  }
}
```

Acceptance scenarios: each state and its order; unreadable permission record; add with one or several actions; missing connection; last action; invalid constraints; removal and focus; limit; pre-defined agent; dialog; denied user.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See an agent's tools and whether they work (Priority: P1)

An editor selects an agent, opens Tools and sees each tool with its state.

**Independent Test**: Select an agent with one tool in each state and one with
several problems at once.

1. **Given** an ordinary agent, **When** Tools opens, **Then** each of its tools
   has a row with its name, "read only", its connection if it has one, and
   Reviewed, Off, Not reviewed or Blocked.
2. **Given** several problems apply, **Then** Blocked comes first, then Not
   reviewed, then Off.
3. **Given** the permission record can't be read, **Then** the tab says that the
   state is unknown and never shows Reviewed.
4. **Given** a pre-defined agent, **Then** the tab says that pre-defined agents
   can't use tools.

### User Story 2 - Add a reviewed tool (Priority: P1)

An editor adds a tool from the reviewed catalog and chooses what it may do.

**Independent Test**: Add a tool with one action, one with several, and try one
whose connection is missing.

1. **Given** **Add a reviewed tool**, **Then** a list with a filter offers the
   reviewed tools that the agent doesn't have.
2. **Given** a tool whose connection isn't in the configuration, **Then** it is
   disabled and says which connection to add first.
3. **Given** a tool with one action, **When** it is added, **Then** its row opens
   with that action chosen.
4. **Given** a tool with several actions, **When** it is added, **Then** its row
   opens and asks for at least one action. The agent has the tool only once an
   action is chosen.
5. **Given** the agent reached the limit of 128, **Then** adding is disabled and
   says why.

### User Story 3 - Limit or remove a tool (Priority: P1)

An editor opens a row, changes actions or input constraints, or removes the tool.

**Independent Test**: With the keyboard only, change both, try to turn off the
last action, enter invalid constraints and remove the tool.

1. **Given** an open row, **Then** it shows the permitted actions and the input
   constraints.
2. **Given** one permitted action is left, **When** the editor turns it off,
   **Then** it stays on and a message says to remove the tool instead.
3. **Given** invalid constraints, **When** they are applied, **Then** the field
   shows the server's message and the previous constraints stay.
4. **Given** a tool is removed, **Then** its row disappears and the focus moves
   to the next row.
5. **Given** an already published tool, **Then** one sentence says, where the
   change is made, that publishing it turned off, removed or with other actions
   or constraints blocks it for good.

### User Story 4 - Manage tools and connections (Priority: P2)

An editor manages the reviewed tools and connections in one dialog.

**Independent Test**: Do everything that today's Tools section offers in the
dialog, with the keyboard only.

1. **Given** **Manage tools and connections**, **Then** a dialog offers
   everything today's Tools section offers, and the section is gone in v2.
2. **Given** a change in the dialog, **Then** the open tab shows its result.
3. **Given** a user without the editor role, **Then** no tool data is returned
   and no change is accepted.

### Edge Cases

- A tool or action that is no longer in the reviewed catalog still has its row,
  as Not reviewed, and can be removed. It must not break the page.
- A tool that was blocked earlier shows Blocked as soon as it is added again.
- Removing the last row moves the focus to **Add a reviewed tool**.
- A slow state answer for an earlier selection must not replace the current one.
- The server refuses a change that would pass the limit, not only the button.
- A long name or connection wraps in the narrow drawer.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Rows**: List only the selected agent's own tools, each with name,
  "read only", connection if any, and state as text.
- **FR-002 States**: Blocked: the permission record refuses the tool, its
  connection or the agent's assignment. Not reviewed: the tool, its connection or
  a permitted action no longer matches the reviewed catalog. Off: the tool or its
  connection is turned off. Otherwise Reviewed. The first that applies wins, in
  this order.
- **FR-003 Unknown state**: When the permission record can't be read, say that
  the state is unknown. Editing keeps working.
- **FR-004 Open row**: Show permitted actions and input constraints with today's
  rules. Refuse to turn off the last action and say to remove the tool instead.
  Today's page keeps its behavior.
- **FR-005 Constraints**: Show a refusal at the field and keep the previous
  constraints.
- **FR-006 Add**: Offer the reviewed tools the agent doesn't have, with a filter.
  Name the missing connection for a tool that can't be added, and never add that
  connection automatically. Open the new row and preselect a single action.
- **FR-007 Remove**: Remove the tool from this agent only, and move the focus to
  the next row.
- **FR-008 Limit**: Disable adding when the agent reached the limit of 128 that
  publishing enforces, and say why.
- **FR-009 Warning**: For published tools, say in one sentence that publishing
  the change blocks the tool for good. Leave it out once #338 is merged.
- **FR-010 Manage dialog**: Offer everything that today's Tools section offers,
  and remove that section from the v2 Studio only.
- **FR-011 Access**: Check the editor role on the server for every read and
  change. Return only identifiers from the permission record. The browser never
  defines a tool, destination or credential reference, and logs never hold
  constraints, schemas or credential references.
- **FR-012 Unsaved changes**: Every change joins the unsaved changes and the
  "Changed in draft" label, compared with the loaded revision as in #150.
- **FR-013 Accessibility**: Everything works by keyboard and in both themes, also
  in the narrow drawer, and meets WCAG 2.2 AA.

### Key Entities

- **Agent tool**: A configured tool with the agent's permitted actions and input
  constraints.
- **Block**: An identifier of a tool, connection or assignment whose calls are
  refused.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For every combination of problems, the row shows the state that
  FR-002 requires, and no refused tool is shown as Reviewed.
- **SC-002**: Everything that today's Tools section offers can be done in the
  dialog.
- **SC-003**: No request without the editor role returns tool data or changes it.
- **SC-004**: One keyboard-only journey (add, limit, remove, manage) passes in
  both themes and in the narrow drawer.

## Assumptions

- #150 is merged and provides the inspector and its replaceable Tools tab. #338
  is open, so the warning is needed.
- Out of scope, with owners: tools that write data (#170), allowing a blocked
  tool again (#338), the header and other tabs (#150, #163, #164), tool calls in
  the Test Lab (#141) and draft storage (#129).
- The limit of 128 counts permitted actions, as publishing does today.
- Merging activates nothing: the v2 shell stays off by default.
- The issue's text wins over its image, whose names are examples. "issue_credit"
  with "Write" is left out (#170).
