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

## Clarifications

### Session 2026-12-26

@marvinbuss's Copilot project decided and posted the answers to Q1 to Q5 (P165-C1), Q9 (P165-A1) and
Q21 (P165-A2) from his account under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).

- Q: Should the tab be laid out like the picture? → A: Yes. A row opens in place, and the two controls are below the list ([Q1](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)).
- Q: Does this feature need its own diagram? → A: No. The guide gets a short table of the four states ([Q2](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)).
- Q: Should adding a reviewed tool that isn't configured yet also turn it on? → A: Yes, in the same step and only in the draft. What is configured but off stays off and shows Off ([Q3](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)).
- Q: Is a tool Blocked when only some of its permitted actions are blocked? → A: Yes, and the open row names them ([Q4](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)).
- Q: Is the dialog reachable when nothing is selected? → A: Yes, also on narrow windows ([Q5](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)).
- Q: What does a row show for input constraints that aren't a valid schema? → A: Not reviewed, because every call is refused although saving and publishing accept them today. The field refuses new ones (agent decision Q6).
- Q: What does a row show when the permission record can't be read? → A: Unknown for every tool, also one that is off, because Blocked would come first. The tab says why and offers Retry (agent decision Q7).
- Q: Does a disabled agent or community change the state of its tools? → A: No. The header already says it, and the state describes the tool (agent decision Q8).
- Q: Does a state say what publishing will do? → A: No. It combines the draft with today's permission record; the warning says what publishing blocks (agent decision Q10).
- Q: When does a tool count as published while a saved personal draft already changes its agent? → A: Always, so the warning is never missing (agent decision Q11).
- Q: What exactly does the warning say is blocked for good? → A: In the tab, the tool's published actions for this agent. In the dialog, a tool or connection that is off or was removed, for every agent (agent decision Q12).
- Q: What does a row show when the reviews leave no output, a reviewed input schema is invalid, or the server doesn't know the destination? → A: Not reviewed, because calls are refused (agent decisions Q14 and Q15).
- Q: What does the tab do with constraints that are a valid schema but that no input can meet? → A: It accepts them, and the row can show Reviewed. The state covers everything except whether an input meets the constraints, which each call checks. One short sentence at the field says so. Only constraints that aren't a valid schema are refused ([Q9](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8105054562)).
- Q: And constraints with an internal reference that leads nowhere? → A: The same as in Q9. Today's check accepts them, no input can meet them, and a stricter check would be a new rule (agent decision Q18).
- Q: May this feature change how today's page behaves? → A: No, only v2. One switch that the composition sets covers every change that would also reach today's page, and tests prove that it behaves as before ([Q21](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8105675423)).

Visual decision: As pictured: each row shows icon, name, "read only" and connection with its state at the right, and opens in place; the two controls are below the list (P165-C1 Q1 A, [answer](https://github.com/PerfectThymeTech/allegro/pull/406#issuecomment-8104149272)). Reading order: rows, each with its open content; Add a reviewed tool; the note; Manage tools and connections.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See an agent's tools and whether they work (Priority: P1)

An editor selects an agent, opens Tools and sees each tool with its state.

**Independent Test**: Select an agent with one tool in each state and one with
several problems at once.

1. **Given** an ordinary agent, **When** Tools opens, **Then** each of its tools
   has a closed row with its name, "read only", its connection if it has one, and
   Reviewed, Off, Not reviewed or Blocked.
2. **Given** several problems apply, **Then** Blocked comes first, then Not
   reviewed, then Off.
3. **Given** the permission record can't be read, **Then** the tab says that the
   state is unknown, never shows Reviewed and offers Retry.
4. **Given** a pre-defined agent, **Then** the tab says that pre-defined agents
   can't use tools.
5. **Given** one of several permitted actions is blocked, **Then** the row shows
   Blocked and, when opened, names the action.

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
6. **Given** a tool that isn't in the configuration yet, **When** it is added,
   **Then** it is also turned on. A configured tool that is off stays off.

### User Story 3 - Limit or remove a tool (Priority: P1)

An editor opens a row, changes actions or input constraints, or removes the tool.

**Independent Test**: With the keyboard only, change both, try to turn off the
last action, enter invalid constraints and remove the tool.

1. **Given** an open row, **Then** it shows the permitted actions and the input
   constraints, with one short sentence that each call checks its input against
   them.
2. **Given** one permitted action is left, **When** the editor turns it off,
   **Then** it stays on and a message says to remove the tool instead.
3. **Given** invalid constraints (no JSON object, too long or not a valid schema),
   **When** they are applied, **Then** the field shows the server's message and the
   previous constraints stay.
4. **Given** a tool is removed, **Then** its row disappears and the focus moves
   to the next row.
5. **Given** an already published tool, **Then** one sentence says, where the
   change is made, that publishing other actions or constraints, or the removal,
   blocks its published actions for this agent for good. The dialog says that
   publishing a tool or connection that is off or was removed blocks it for good.

### User Story 4 - Manage tools and connections (Priority: P2)

An editor manages the reviewed tools and connections in one dialog.

**Independent Test**: Do everything that today's Tools section offers in the
dialog, with the keyboard only.

1. **Given** **Manage tools and connections**, **Then** a dialog offers
   everything today's Tools section offers, and the section is gone in v2.
2. **Given** a change in the dialog, **Then** the open tab shows its result.
3. **Given** a user without the editor role, **Then** no tool data is returned
   and no change is accepted.
4. **Given** nothing is selected, **Then** the inspector shows a hint and
   **Manage tools and connections**. On narrow windows **Tools** opens the dialog.

### Edge Cases

- A tool or action that is no longer in the reviewed catalog still has its row,
  as Not reviewed, and can be removed. It must not break the v2 page.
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
  connection or at least one permitted action. Not reviewed: the tool, its
  connection or a permitted action no longer matches the reviewed catalog, the
  server doesn't know its destination, an input schema or the constraints aren't
  valid, or the reviews leave no output that a call may return. Off: the tool or
  its connection is turned off. Otherwise Reviewed. The first that applies wins,
  in this order. The rules are those that decide a call, and a test compares both.
  The state doesn't say whether a given input meets the constraints or the
  reviewed input schemas: each call checks that.
- **FR-003 Unknown state**: When the permission record can't be read, say that
  every state is unknown and offer Retry. Editing keeps working.
- **FR-004 Open row**: Show permitted actions and input constraints with today's
  rules, and name blocked actions. Refuse to turn off the last action and say to
  remove the tool instead.
- **FR-005 Constraints**: Show a refusal at the field and keep the previous
  constraints. Refuse only what today's rules refuse and constraints that aren't a
  valid schema. One short sentence at the field says that each call checks its
  input against the constraints.
- **FR-006 Add**: Offer the reviewed tools the agent doesn't have, with a filter.
  Name the missing connection for a tool that can't be added, and never add that
  connection automatically. Open the new row and preselect a single action. Turn
  on a tool that wasn't configured yet, in the draft only.
- **FR-007 Remove**: Remove the tool from this agent only, and move the focus to
  the next row.
- **FR-008 Limit**: Disable adding when the agent reached the limit of 128 that
  publishing enforces, and say why.
- **FR-009 Warning**: Say in one sentence what publishing blocks for good. In the
  open row of a published tool: its published actions for this agent, after a
  change or removal. In the dialog: a tool or connection that is off or was
  removed. Leave both out once #338 is merged.
- **FR-010 Manage dialog**: Offer everything that today's Tools section offers,
  and remove that section from the v2 Studio only. It opens from the Tools tab,
  the empty inspector and, on narrow windows, the **Tools** button.
- **FR-011 Access**: Check the editor role on the server for every read and
  change. Return only identifiers from the permission record. The browser never
  defines a tool, destination or credential reference, and logs never hold
  constraints, schemas or credential references.
- **FR-012 Unsaved changes**: Every change joins the unsaved changes and the
  "Changed in draft" label, compared with the loaded revision as in #150.
- **FR-013 Accessibility**: Everything works by keyboard and in both themes, also
  in the narrow drawer, and meets WCAG 2.2 AA.
- **FR-014 Only in v2**: Today's page behaves exactly as before, also for the
  last action, for constraints that aren't a valid schema and for a tool that left
  the reviewed catalog.

### Key Entities

- **Agent tool**: A configured tool with the agent's permitted actions and input
  constraints.
- **Block**: An identifier of a tool, connection or assignment whose calls are
  refused.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For every combination of problems, the row shows the state that
  FR-002 requires. A tool shows Reviewed only if none of its calls is
  refused for another reason than its input.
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
