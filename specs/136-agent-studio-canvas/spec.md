# Feature Specification: Agent Studio canvas and inspector

**Feature Branch**: `marvinbuss-136-agent-studio-canvas`

**Issue**: #136 · Part of #176

**Created**: 2026-12-25

**Status**: Draft

**Input**: Replace the Studio page content in the Console v2 shell with a
full-height canvas and a side inspector. Keep the legacy console unchanged.

Observed: editors scroll between a small graph and a settings panel below it.
Expected: the graph fills the page and the settings of the selected item sit beside it.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 shell an editor sees all communities and agents on a full-height canvas and edits the selected item in an inspector beside it.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors using the v2 shell see a new Studio page."},
    "intentChanged": {"value": "yes", "fact": "Issue #136 asks for a new layout and new card, edge and drawer behavior."},
    "interaction": {"value": "yes", "fact": "Selection, layout, keyboard use and the narrow drawer change on one page."},
    "interface": {"value": "no", "fact": "The issue excludes new APIs and contracts; the page uses the existing editor events."},
    "data": {"value": "no", "fact": "No stored data changes; canvas positions reuse the existing browser record."},
    "access": {"value": "no", "fact": "The page keeps the editor-only binding and the existing server check."},
    "security": {"value": "no", "fact": "No new input, endpoint, credential or trust boundary."},
    "privacy": {"value": "no", "fact": "The same configuration is shown to the same editors; no names or prompts are logged."},
    "breaking": {"value": "no", "fact": "The legacy page and all routes stay as they are; v2 is off by default."},
    "destructive": {"value": "no", "fact": "Existing delete and publish actions are reused unchanged."},
    "irreversible": {"value": "no", "fact": "The previous frontend selection or a revert restores today's page."}
  }
}
```

Acceptance scenarios: US1 scenarios 1-4, US2 scenarios 1-3 and US3 scenarios 1-3 below.

## Clarifications

### Session 2026-12-25

Answered in [presentation P136-C1](https://github.com/PerfectThymeTech/allegro/pull/319#issuecomment-8075251204) with the recommended options, under
@marvinbuss's standing delegation for this work.

- Q: Should the page read as the images in #136 show? → A: Yes: bar, canvas, legend at the top right, inspector on the right.
- Q: Does the documentation need a new diagram? → A: No, the text describes it.
- Q: Where is the outline of all items? → A: In a panel at the left of the canvas, opened and closed with an "Outline" button in the studio bar, closed at first.
- Q: How does an editor reach "Add a community" and Tools below 960 px without a selection? → A: An "Add and tools" button in the studio bar opens the drawer.

Visual decision: studio bar on top, canvas on the left, legend at the top right of the canvas, inspector on the right, as in the #136 images

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Edit beside the canvas (Priority: P1)

An editor sees every community, its agents and how requests move between
them, selects one and edits it without losing sight of the canvas.

**Why this priority**: It is the outcome the issue asks for.

**Independent Test**: Open Studio in the v2 shell with a sample configuration,
select each kind of item, change a value and publish.

**Acceptance Scenarios**:

1. **Given** the v2 shell at desktop size, **When** an editor opens Studio,
   **Then** the studio bar, canvas and inspector fill the window and the page
   itself doesn't scroll.
2. **Given** nothing is selected, **When** the editor looks at the inspector,
   **Then** it offers "Add a community" and the Tools section.
3. **Given** a card, group header or outline item, **When** the editor selects
   it, **Then** the inspector shows today's settings for it, with the same
   validation, errors and publishing.
4. **Given** the legacy shell, **When** an editor opens the page, **Then** its
   content and routes are the same as before.

### User Story 2 - Read the flow at a glance (Priority: P1)

An editor recognizes entry agents, additions, tools, item states and paths
without opening anything.

**Why this priority**: The canvas has no value if its states can't be told apart.

**Independent Test**: Show a configuration that contains every state and check
the visible text and marks on each item, in both themes and without colour.

**Acceptance Scenarios**:

1. **Given** agents with additions and tools, **When** the canvas is shown,
   **Then** cards show the entry mark, voice and text additions and the number
   of tools, and Routing shows how many communities it can route to.
2. **Given** default, custom, unreachable, invalid and disabled items, **When**
   the canvas is shown, **Then** each state has its own text, icon or line style.
3. **Given** the default flow, **When** the canvas is shown, **Then** the fixed
   Welcome to Routing step, routing, handovers and the path to Goodbye differ
   by line style or label.

### User Story 3 - Work by keyboard and on narrow windows (Priority: P1)

A keyboard or screen-reader user reaches the same items, and an editor with a
narrow window keeps every function.

**Why this priority**: Accessibility is a release requirement, not an addition.

**Independent Test**: Complete a selection and an edit using only the keyboard,
then repeat it in a window narrower than 960 px, in both themes.

**Acceptance Scenarios**:

1. **Given** the canvas or outline, **When** a user moves by keyboard, **Then**
   every community and agent can be focused and selected, with visible focus,
   a clear name and an announced selected state.
2. **Given** a window narrower than 960 px, **When** an item is selected,
   **Then** the inspector opens as a drawer over the canvas and takes focus.
3. **Given** the open drawer, **When** the user presses Esc or Close, **Then**
   it closes and focus returns to the control that opened it.

### Edge Cases

- A collapsed group hides its cards but stays selectable and keeps its edges.
- Selecting another item, closing the inspector or resizing the window keeps
  unpublished edits and their errors.
- An item that is both invalid and unreachable or disabled shows every state.
- If loading fails, today's error and retry are shown instead of an empty canvas.
- If this browser can't store positions, the canvas still works with the
  default layout.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: In the v2 shell, Studio MUST show the studio bar, canvas and
  inspector in the window without page scrolling. The inspector may scroll
  internally. Access stays editor-only with the existing server check. The
  legacy page and all routes MUST stay unchanged.
- **FR-002**: Communities MUST be groups that contain their agent cards. Cards
  MUST show the entry agent, voice and text additions and tool count. Routing
  MUST show the number of routable communities. Group headers keep the collapse
  control. Items stay movable and reuse the positions already saved in the browser.
- **FR-003**: Default, custom, unreachable, invalid and disabled items MUST be
  distinguishable without colour. Dim disabled and unreachable items except
  for their names. A legend MUST explain all states and line styles.
- **FR-004**: The canvas MUST show the fixed Welcome to Routing step, routing,
  handovers and the path to Goodbye as distinct edges. Link handles appear on
  hover or focus and follow today's linking rules.
- **FR-005**: Selecting a card, group header or outline item MUST open today's
  settings for it in the inspector, with the same validation, messages and
  publishing. With no selection the inspector MUST show "Add a community" and
  Tools. Everything editable today MUST stay editable. An "Outline" button in
  the studio bar MUST open and close a panel at the left of the canvas that
  lists all items; it is closed at first.
- **FR-006**: Every item and control MUST be reachable and usable by keyboard
  with visible focus, a clear name and a selected state. Both themes MUST meet
  WCAG 2.2 AA contrast.
- **FR-007**: Below 960 px the inspector MUST become a drawer that opens on
  selection, takes focus, closes with Esc or Close and returns focus to the
  control that opened it. An "Add and tools" button in the studio bar MUST
  open it without a selection. Unpublished edits survive.
- **FR-008**: The feature MUST NOT add an API, permission, stored data or
  contract, and MUST NOT log names or prompts.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every setting that can be edited and published today can be
  edited and published from the new page.
- **SC-002**: At 1440 × 900 and 1024 × 768 the page has no vertical or
  horizontal scrolling of its own.
- **SC-003**: One keyboard-only journey (select, edit, close, continue)
  succeeds in both themes, at desktop size and in the drawer.
- **SC-004**: Each of the five states and four path types is identifiable from
  text, icon or line style alone.

## Assumptions

- The images in #136 show the layout and character to match, not
  measurements, wording or sample data.
- The "changed in draft" dot waits for change records from #129 and isn't part
  of this work.
- Out of scope, with owners: inspector tabs and history (#150), Add and Test
  buttons and warnings bar (#151), lenses, zoom and minimap (#162), prompt
  stack (#163), Handovers tab (#164), Tools tab (#165), selection links in the
  URL (#134) and drafts (#129).
- The v2 shell stays off by default. Activation and deployment are separate (#297).
