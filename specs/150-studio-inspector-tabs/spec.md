# Feature Specification: Console v2 · Agent Studio inspector

**Feature Branch**: `copilot/feature-inspector-header-tabs-history`

**Issue**: #150 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-26

**Status**: Draft

**Observed**: The Studio inspector is one long form. Editors scroll to find a
setting and can't see at a glance whether an agent is on, was changed, or when
it was last published.

**Expected**: In the v2 shell, the inspector has a header with status, tabs for
the settings, and a history of the published revisions that changed the agent.
Communities use the same layout.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 Studio, the selected agent or community has a header with its status, keyboard-operable tabs with today's controls and, for agents, a history of the published revisions that changed it.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #150 changes the inspector that editors use."},
    "intentChanged": {"value": "yes", "fact": "One form becomes a header and tabs, and agents gain a history."},
    "interaction": {"value": "yes", "fact": "New header switch, labels, tabs, history list and last published line."},
    "interface": {"value": "yes", "fact": "New read-only management endpoint for an agent's history, mounted only for the v2 shell."},
    "data": {"value": "no", "fact": "Reads the change stamps stored with each revision (publication.agentStamps); no schema, index or write changes."},
    "access": {"value": "yes", "fact": "A new endpoint returns past revision data. It needs the same editor role, checked on the server for every call."},
    "security": {"value": "no", "fact": "Same sign-in, session boundary and service identity as the Releases endpoints."},
    "privacy": {"value": "yes", "fact": "Shows past publishers' names for each agent. Prompt text is never returned."},
    "breaking": {"value": "no", "fact": "Today's page keeps its form and existing endpoints do not change."},
    "destructive": {"value": "no", "fact": "The history only reads; edits use today's actions and stay unsaved until the editor saves or publishes."},
    "irreversible": {"value": "no", "fact": "The v2 shell is off by default and the inspector can be removed without data changes."}
  }
}
```

Acceptance scenarios: header for each kind of agent; accepted and refused switches; tabs by keyboard; history with paging, empty and failed states; community layout; denied and legacy-shell cases.

## Clarifications

### Session 2026-12-26

@marvinbuss's Copilot project posted these answers (P150-C1) from his account
under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).

- Q: Should the header, tab bar and last published line stay in place while only the open tab scrolls? → A: Yes, as pictured, for agents and communities ([Q1](https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8085370562)).
- Q: Does this feature need its own diagram? → A: No. Update the text of the two guides ([Q2](https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8085370562)).
- Q: Is an agent or community still labelled as changed after its draft is saved? → A: Yes. "Changed in draft" stays until the change is published or undone ([Q3](https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8085370562)).
- Q: Which changes set the label? → A: The item's own settings, including an agent's tools, as in History. A changed handover or connection alone does not. After a save, undoing a change clears the label once the undo is saved too (agent decision Q4).

Visual decision: Fixed header, tab bar and last published line; only the open tab scrolls between them (P150-C1 Q1 A, [answer](https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8085370562)). Reading order: name and role, switch, labels, tabs, open tab, last published line.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See an agent's status and switch it (Priority: P1)

An editor selects an agent and sees what it is, whether it is on and whether it
has unsaved changes.

**Independent Test**: Select an ordinary, an entry, a disabled and a pre-defined
agent, and use the switch on each.

1. **Given** the entry agent of Billing, **When** it is selected, **Then** the
   header shows its name, "Specialist · Entry agent of Billing", an on/off
   switch, and labels for changes in the draft, tools and handovers. Labels with
   a count of zero are hidden.
2. **Given** a disabled agent, or one in an invalid or unreachable community,
   **Then** the header says so in words.
3. **Given** an agent that may be switched off, **When** the editor uses the
   switch, **Then** the change joins the unsaved changes.
4. **Given** today's rules refuse the change, such as for an entry agent,
   **Then** the switch stays as it was and the rule's message is shown.
5. **Given** a pre-defined agent, **Then** the switch is disabled and says why.

### User Story 2 - Reach settings through tabs (Priority: P1)

An editor moves between Instructions, Handovers, Tools and History without
scrolling through one long form.

**Independent Test**: With the keyboard only, open each tab, edit a setting and
select another agent.

1. **Given** a selected agent, **Then** the first three tabs together offer
   every control of today's agent settings, with name and community first in
   Instructions.
2. **Given** the Tools tab is open, **When** another agent is selected, **Then**
   Tools stays open.
3. **Given** **Delete agent** in the header, **When** it is used, **Then** it
   asks for confirmation as today.
4. **Given** text or a choice that isn't applied yet, **When** the editor opens
   another tab and returns, **Then** it is still there.

### User Story 3 - See when an agent changed (Priority: P2)

An editor sees which published revisions changed the agent, when and by whom.

**Independent Test**: Publish more than ten revisions that change one agent and
some that don't, then open History.

1. **Given** those revisions, **When** History opens, **Then** it lists only the
   ones that changed this agent, newest first, with revision, date and editor.
   Ten show first, and **Show older** adds more until the revision that created
   the agent, which is marked.
2. **Given** a published agent, **Then** a line at the bottom says when it was
   last published, by whom and in which revision. **Given** a new agent, **Then**
   it says "Not published yet" and History is empty.
3. **Given** the history can't be read, **Then** the tab says so and offers
   **Retry**, while the other tabs keep working.
4. **Given** a user without the editor role, **Then** neither the settings nor
   the history are returned.

### User Story 4 - Edit a community in the same layout (Priority: P2)

An editor selects a community and finds the same header and tabs.

**Independent Test**: Select a custom, an unreachable and a default community.

1. **Given** a custom community, **Then** the header shows its name, a switch
   and labels such as "Routable" and "Unreachable", and the tabs **Settings**
   and **Connections** offer today's controls.
2. **Given** a default community, **Then** the inspector says it is fixed and
   has no switch.

### Edge Cases

- A slow history answer for an earlier selection must not replace the current one.
- A revision published while History is open must not duplicate or skip rows
  when older ones are loaded.
- A revision that changed only the agent's handovers is not in its history,
  because the stored record covers the agent's own settings and tools only.
- A revision stored without change records adds no row, except when it is the
  first one that contains the agent. The history never guesses.
- Without a recorded editor name, say "Author not recorded", as Releases does.
  Never show an account ID.
- An agent or community deleted while selected closes the inspector, as today.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Header**: Show the name, a line with role and community, an on/off
  switch, and labels for changes in the draft, tools and handovers. Hide a label
  with a count of zero. Say in words when the agent is disabled or its community is
  invalid or unreachable. The handover count matches the Handovers tab and leaves
  out Goodbye and the Routing path.
- **FR-002 Switch**: Apply today's rules through today's actions. A refusal
  leaves the switch unchanged and shows the rule's message. For pre-defined
  agents it is disabled with the reason.
- **FR-003 Changed label**: Show "Changed in draft" when the agent's or
  community's own settings differ from the published revision the draft started
  from. Keep it after the draft is saved, until the change is published or
  undone. Don't show other users' changes.
- **FR-004 Tabs**: Offer Instructions, Handovers, Tools and History for agents,
  and Settings and Connections for communities. Keep the open tab when another
  agent is selected, and keep unapplied input when the tab changes. Only the
  open tab scrolls; the header, tab bar and last published line stay in place.
- **FR-005 Controls**: Keep every control that today's settings have, including
  **Restore default**. **Delete** moves to the header and still asks for
  confirmation. Adding an agent moves to #151's Add menu: Settings keeps today's
  **Add an agent** form only while that menu isn't in the v2 Studio.
- **FR-006 History**: List the published revisions that changed the agent, from
  the change records stored with each revision, newest first, ten at a time.
  Show revision, date and editor and mark the one that created the agent. Don't
  list drafts or say what changed. Loading, empty and failed states stay inside
  the tab, with **Retry**.
- **FR-007 Last published**: Show when, by whom and in which revision the agent
  was last published, or "Not published yet". Times are in UTC.
- **FR-008 Access**: Check the editor role on the server for every read and
  change. The history returns revision numbers, dates and editor names, never
  prompt text or account IDs. Offer it only in the v2 shell; today's page keeps
  its form.
- **FR-009 Accessibility**: Everything works by keyboard and in both themes,
  also in the narrow drawer, and meets WCAG 2.2 AA. No status relies on colour
  alone.
- **FR-010 Replaceable tabs**: Each tab can be replaced on its own, so that #163,
  #164 and #165 can each change one.

### Key Entities

- **Agent history entry**: A published revision that changed the agent: number,
  date, editor, and whether it created the agent.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every setting that today's form offers can be found and changed in
  the new inspector.
- **SC-002**: For a test agent, the history lists exactly the revisions whose
  stored record names it, and marks the right one as its creation.
- **SC-003**: No request from a non-editor or in the legacy shell returns
  history, and no response contains prompt text.
- **SC-004**: One keyboard-only journey through the header, tabs and history
  passes in both themes and in the narrow drawer.

## Assumptions

- #136 (Studio canvas) and #138 (Releases) are already in the code and provide
  the inspector's place and the revision listing.
- Out of scope, with owners: prompt stack (#163), new handover rows (#164), new
  tool rows (#165), adding agents and communities (#151), what changed in a
  revision (#138), draft storage (#129), local times (#168) and a history for
  communities.
- Merging activates nothing: the v2 shell stays off by default.
- The issue's text wins over its images, whose names, numbers and dates are
  examples.
