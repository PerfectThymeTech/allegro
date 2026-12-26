# Feature Specification: Agent Studio toolbar and reachability

**Feature Branch**: `copilot/add-toolbar-and-reachability`

**Issue**: #151 · Part of #176

**Created**: 2026-12-26

**Status**: Draft

**Input**: Add an Add menu and a Test agent button to the Agent Studio toolbar,
a warnings bar with one-click fixes, and a count of affected communities in the
navigation. Only in the v2 console.

Observed: editors look for the right form in a long column, and learn about
problems that block a release only when they try to publish.
Expected: everything can be added from one menu, and problems are named on the
page and in the navigation, with a one-click fix for the common ones.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 console an editor adds every kind of item from one menu, opens the Test Lab from the toolbar, and sees and fixes reachability and publishing problems from a warnings bar and a navigation count.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors using the v2 console see new controls and warnings."},
    "intentChanged": {"value": "yes", "fact": "Issue #151 asks for a menu, dialogs, a warnings bar and a navigation count that don't exist today."},
    "interaction": {"value": "yes", "fact": "Adding items, fixing problems and opening the Test Lab get new controls, also by keyboard."},
    "interface": {"value": "no", "fact": "The issue reuses the existing editor actions and rules; no API or contract changes."},
    "data": {"value": "no", "fact": "Items go into the existing unsaved changes; no stored format changes."},
    "access": {"value": "no", "fact": "Every change keeps the existing editor check on the server; Test agent only reflects the existing tester role."},
    "security": {"value": "no", "fact": "No new endpoint, credential or trust boundary; the dialogs send the fields of today's forms."},
    "privacy": {"value": "no", "fact": "Names are shown only to editors who can already read them; nothing new is stored or logged."},
    "breaking": {"value": "no", "fact": "Today's page keeps its forms and v2 is off by default."},
    "destructive": {"value": "no", "fact": "Disable changes only unsaved changes and can be switched back before publishing."},
    "irreversible": {"value": "no", "fact": "Nothing is live before publishing, and a revert restores the previous toolbar."}
  }
}
```

Acceptance scenarios: US1 scenarios 1-5, US2 scenarios 1-6 and US3 scenarios 1-3 below.

## Clarifications

### Session 2026-12-26

Answered in [presentation P151-C1](https://github.com/PerfectThymeTech/allegro/pull/351#issuecomment-8083949854), posted from @marvinbuss's
account under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) to apply recommended options.

- Q: Should the toolbar and the warnings bar be arranged as the images in #151 show? → A: Yes, with one line per kind of problem below the canvas, those that block publishing first.
- Q: Does the documentation need a new diagram? → A: No, the text describes it.
- Q: Is a community without an enabled entry agent also listed as unreachable? → A: No, only for its entry agent. It appears as unreachable later if it still is.
- Q: What is selected after adding a handover, connection or Routing link? → A: The item whose settings list the new link: the source agent, the source community, or the community that Routing now links to. Lines on the canvas stay as they are.
- Q: Does the Add menu replace the "Add a community" form in the v2 inspector? → A: Yes. The empty inspector shows only Tools, and the "Add and tools" button on narrow windows becomes "Tools". Today's page keeps its forms.

Visual decision: Add and Test agent at the right end of the toolbar, warnings bar below the canvas and left of the inspector with one line per kind of problem, message left and actions right, as in the #151 images

Diagram decision: not required

Change to #136: this feature replaces two approved details of
[#136](../136-agent-studio-canvas/spec.md). Its FR-005 shows "Add a community"
in the inspector without a selection, and its FR-007 names the button on narrow
windows "Add and tools". FR-012 below replaces both.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Add from one menu (Priority: P1)

An editor adds a community, agent, handover, community connection or Routing
link from one menu, without looking for a form.

**Why this priority**: Adding items is the most frequent task on the page.

**Independent Test**: Add one item of each kind from the menu, cause one
refusal, and publish.

**Acceptance Scenarios**:

1. **Given** the toolbar, **When** an editor opens Add, **Then** the menu offers
   Community, Agent, Handover, Community connection and Routing link, and each
   opens a dialog with the fields of today's form.
2. **Given** a completed dialog, **When** the editor saves it, **Then** the item
   is in the unsaved changes and selected on the canvas. For a handover,
   connection or Routing link, the item whose settings list it is selected.
3. **Given** a rule refuses the item, **When** the editor saves the dialog,
   **Then** the dialog stays open with its entries and shows the rule's message.
4. **Given** an entry can't be used now, **When** the menu is open, **Then** the
   entry is disabled and says why.
5. **Given** no selection, **When** the editor looks at the inspector, **Then**
   it shows only Tools, and on narrow windows the button that opens it reads
   "Tools".

### User Story 2 - See and fix problems (Priority: P1)

An editor sees which communities have a problem, and fixes the common ones
with one click.

**Why this priority**: Without it, problems surface only when publishing fails.

**Independent Test**: Load a configuration with every kind of problem, use each
action and check that the bar changes, then fix everything and check that it
disappears.

**Acceptance Scenarios**:

1. **Given** enabled communities that no caller can reach, **When** the editor
   opens Studio, **Then** the bar names them and offers "Add handover from
   Routing" and "Disable".
2. **Given** that warning, **When** the editor chooses "Add handover from
   Routing", **Then** the named communities become routable in the unsaved
   changes and the warning disappears.
3. **Given** that warning, **When** the editor chooses "Disable", **Then** the
   named communities are disabled in the unsaved changes without a confirmation.
4. **Given** a community without an enabled entry agent or without a routing
   description, **When** the bar is shown, **Then** it says so and its action
   selects that community.
5. **Given** a pre-defined agent is missing, **When** the bar is shown, **Then**
   it shows that message without an action.
6. **Given** several problems, **When** the bar is shown, **Then** those that
   block publishing come first. **Given** none, **Then** there is no bar.

### User Story 3 - Test and notice from anywhere (Priority: P2)

An editor opens the Test Lab from the toolbar, and sees from any page that
Agent Studio has open warnings.

**Why this priority**: It saves steps, but the first two stories work without it.

**Independent Test**: With and without the tester role, check the button. Then
open another page and read the navigation entry, also with a screen reader.

**Acceptance Scenarios**:

1. **Given** the tester role, **When** the editor presses Test agent, **Then**
   the Test Lab opens.
2. **Given** no tester role, **When** the toolbar is shown, **Then** the button
   is disabled and says why.
3. **Given** warnings exist, **When** the editor is on any page, **Then** the
   Agent Studio entry shows the number of affected communities, and screen
   readers announce it.

### Edge Cases

- A community has several problems: the bar names it in each line that applies,
  and the navigation counts it once.
- An enabled community without an enabled entry agent is also unreachable: only
  the entry agent line names it.
- Closing a dialog without saving changes nothing and returns focus to Add.
- The unsaved changes changed elsewhere before a fix is pressed: the fix applies
  only to communities that still have the problem.
- An editor loses the editor role while a dialog is open: the change is refused.
- Opening the Test Lab with unsaved changes shows today's warning about leaving.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The v2 Studio toolbar MUST have an Add menu with Community, Agent,
  Handover, Community connection and Routing link. Each MUST open a dialog with
  the fields of today's form. A Routing link has no form today; its dialog asks
  only for a community that Routing doesn't link to yet.
- **FR-002**: Saving a dialog MUST add the item to the editor's unsaved changes
  under today's rules, close the dialog and select the item on the canvas. For a
  handover it MUST select the source agent, for a connection the source
  community and for a Routing link the linked community. If a rule refuses it,
  the dialog MUST stay open with its entries and show the rule's message.
- **FR-003**: A menu entry that can't be used now MUST be disabled and say why:
  a missing selection, no possible target, or an existing limit of the
  configuration that is reached.
- **FR-004**: Test agent MUST open the Test Lab. Without the tester role it MUST
  be disabled and say why.
- **FR-005**: The warnings bar MUST name the enabled communities that no caller
  can reach, except those without an enabled entry agent. "Add handover from
  Routing" MUST make them routable and "Disable" MUST disable them, without a confirmation, in the unsaved changes only.
- **FR-006**: The bar MUST name each enabled community without an enabled entry
  agent and each community without a routing description, with an action that
  selects it. It MUST show a missing pre-defined agent without an action.
- **FR-007**: The bar MUST be below the canvas with one line per kind of
  problem. Problems that block publishing MUST come first. Without problems
  there MUST be no bar. The bar MUST follow the unsaved changes, and MUST use
  the existing rules only.
- **FR-008**: For editors, the Agent Studio entry in the navigation MUST show
  the number of affected communities on every page, and in its accessible name.
  It MUST use the unsaved changes when they exist and the live revision
  otherwise. Without warnings it MUST show no number.
- **FR-009**: Every change MUST check the editor role on the server, as today.
- **FR-010**: Menu, dialogs, bar and count MUST work with the keyboard, with
  visible focus and announced messages, and MUST meet WCAG 2.2 AA contrast in
  both themes.
- **FR-011**: Today's page MUST keep its forms and behavior. The feature MUST
  NOT add an API, permission, stored data or validation rule.
- **FR-012**: In v2 the Add menu MUST replace the "Add a community" form in the
  inspector. Without a selection the inspector MUST show only Tools, and the
  button that opens it on narrow windows MUST read "Tools".

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor can add each of the five kinds of item from the toolbar
  without scrolling to a form.
- **SC-002**: One click makes every community named as unreachable reachable.
- **SC-003**: A configuration for which the bar shows no blocking problem is not
  refused at publishing for an entry agent, a routing description or a missing
  pre-defined agent.
- **SC-004**: One keyboard-only journey (add, refusal, correct, fix a warning)
  succeeds in both themes.

## Assumptions

- The images in #151 show the layout and character to match, not measurements,
  names or numbers. The other controls in the 1100 px image belong to other
  issues.
- Agent and Community connection start from the selected community, and Handover
  from the selected agent, as in today's forms.
- A community without a routing description is reported even when it is
  disabled, because it blocks publishing today.
- A missing pre-defined agent counts as one affected community, the default
  community it belongs to.
- "Disable" and "Add handover from Routing" act on all communities named in the
  message, as "Disable both" in the image shows.
- The Test Lab keeps testing the published configuration.
- Out of scope, with owners: canvas and inspector frame (#136), inspector
  details (#150), lenses and zoom (#162), handovers per agent (#164), testing a
  draft (#347) and changes to saved drafts (#129).
