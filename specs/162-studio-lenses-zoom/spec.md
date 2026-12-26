# Feature Specification: Agent Studio lenses, zoom and minimap

**Feature Branch**: `copilot/feature-console-v2-agent-studio`

**Issue**: #162 · Part of #176

**Created**: 2026-12-26

**Status**: Draft

**Input**: Add a Structure / Voice / Text view, a canvas toolbar with zoom and
outline, and a minimap to the Agent Studio canvas, and remember them in the
browser. Only in the v2 console.

Observed: the canvas has only the default zoom buttons, doesn't show the zoom
level, and gives no overview of a large configuration. Editors can't see at a
glance which agents have an addition for voice or for text.
Expected: one control highlights the agents with an addition, one toolbar holds
zoom and outline, a minimap shows the position, and the view is kept.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 console an editor highlights agents with a voice or text addition, zooms in visible steps, moves with a minimap, and finds the same view again in this browser.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors using the v2 console see new controls on the canvas."},
    "intentChanged": {"value": "yes", "fact": "Issue #162 asks for a view control, a toolbar, a minimap and a remembered view that don't exist today."},
    "interaction": {"value": "yes", "fact": "Zoom, outline, keyboard use and the look of agent cards change on one page."},
    "interface": {"value": "no", "fact": "The issue allows no new data; no API or contract changes."},
    "data": {"value": "no", "fact": "Only view settings are kept, in the browser; no configuration, draft or server record changes."},
    "access": {"value": "no", "fact": "The page keeps its editor-only binding and the existing server check."},
    "security": {"value": "no", "fact": "No new endpoint, credential or trust boundary; stored view values are checked before use."},
    "privacy": {"value": "no", "fact": "The browser record holds the view, zoom and position only, no names or prompts, and never leaves the browser."},
    "breaking": {"value": "no", "fact": "Today's page and its graph stay as they are; v2 is off by default."},
    "destructive": {"value": "no", "fact": "Nothing is deleted; saved card positions stay as they are."},
    "irreversible": {"value": "no", "fact": "A revert restores the previous canvas; a leftover browser record has no effect."}
  }
}
```

Acceptance scenarios: US1 scenarios 1-4, US2 scenarios 1-5, US3 scenarios 1-3 and US4 scenarios 1-4 below.

## Clarifications

### Session 2026-12-26

Answered in [presentation P162-C1](https://github.com/PerfectThymeTech/allegro/pull/397#issuecomment-8100812580), posted from @marvinbuss's
account. Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not personally by @marvinbuss.

- Q: Should the canvas look and read as in the three images of the issue, with readable agent names as the one difference? → A: Yes (Q1). Names of faded agents stay readable (FR-002).
- Q: Does the documentation need a new diagram for this feature? → A: No, text and a table of the keys (Q2, FR-013).
- Q: What should the canvas show when its size changes, for example when the outline opens or the window gets smaller? → A: The zoom and position the editor chose, or that were restored. Until the editor has changed something, everything fits (Q3, FR-010).

Visual decision: as in the images of #162 with readable names on faded agents (Q1): view control right of the title, legend top right, toolbar bottom left, minimap bottom right; in Voice and Text the agents with an addition stand out first

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See who has an addition (Priority: P1)

An editor switches to Voice or Text and sees which agents have an addition.

**Why this priority**: It answers a question the canvas can't answer today.

**Independent Test**: With agents that have a voice addition, a text addition,
both or none, switch the view and check which cards fade.

**Acceptance Scenarios**:

1. **Given** the studio bar, **When** the page opens for the first time,
   **Then** a control next to the title offers Structure (chosen), Voice and Text.
2. **Given** Voice or Text, **When** the canvas is shown, **Then** agents
   without that addition fade, and communities and lines look the same.
3. **Given** a selected agent without that addition, **When** the view is Voice
   or Text, **Then** its selection marking keeps its full strength.
4. **Given** a screen reader, **When** the editor changes the view, **Then** it
   is announced once, for example "Voice view: 3 of 9 agents have a voice addition."

### User Story 2 - Zoom and open the outline (Priority: P1)

An editor zooms in steps, reads the level and fits everything to the screen,
with the pointer or the keyboard.

**Why this priority**: Zoom and outline are used in every session.

**Independent Test**: Go through both limits with buttons and keys, fit the
canvas, and type the same characters in a text field.

**Acceptance Scenarios**:

1. **Given** the canvas, **When** the editor looks at its bottom left, **Then** a
   toolbar offers Show outline, Zoom out, the level in percent, Zoom in and Fit
   to screen. The default zoom buttons and the Outline button in the studio bar
   are gone.
2. **Given** a level between the limits, **When** the editor presses a zoom
   button, **Then** the level changes by 10 percentage points, and at 20 or 200
   percent the button for that direction is disabled.
3. **Given** a small configuration, **When** the editor chooses Fit to screen,
   **Then** everything is visible and the level isn't above 100 percent.
4. **Given** focus on the canvas, **When** the editor presses +, -, 0 or F,
   **Then** it zooms in, zooms out, goes to 100 percent or fits. In a text field
   the character is typed and the canvas doesn't change.
5. **Given** the focus in the open outline, **When** the editor presses Esc,
   **Then** the outline closes and the focus returns to its button.

### User Story 3 - Find the way in a large configuration (Priority: P2)

An editor with many communities sees the current position and jumps elsewhere.

**Why this priority**: It helps only with large configurations.

**Independent Test**: Load 50 communities with 200 agents and move to a distant
one with the minimap.

**Acceptance Scenarios**:

1. **Given** a canvas with room for it, **When** the editor looks at the bottom
   right, **Then** a minimap shows the communities and the visible part, and
   marks selected, unreachable and invalid communities.
2. **Given** the minimap, **When** the editor clicks or drags in it, **Then**
   the canvas moves there.
3. **Given** a small canvas, **When** the page is shown, **Then** the minimap is
   hidden, and toolbar and legend don't cover each other.

### User Story 4 - Come back to the same view (Priority: P2)

An editor returns in the same browser and continues where they left.

**Why this priority**: It saves steps, but the other stories work without it.

**Independent Test**: Set a view, zoom and position, reload, and compare. Repeat
as another user and with a browser that can't store anything.

**Acceptance Scenarios**:

1. **Given** an earlier visit in this browser, **When** the editor returns,
   **Then** view, zoom and position are as they left them.
2. **Given** a first visit, **When** the page opens, **Then** Structure is chosen
   and everything fits the screen.
3. **Given** another user in the same browser, **When** they open the page,
   **Then** they get their own view.
4. **Given** a zoom or position that the editor chose or that was restored,
   **When** the canvas changes its size, for example because the outline opens,
   **Then** zoom and position stay. Before that, everything fits again.

### Edge Cases

- The level isn't a multiple of 10 after using the wheel, a pinch or Fit to
  screen: a button still changes it by 10 points and stops at the limit.
- A configuration is too large to fit at 20 percent: Fit to screen stops at 20.
- A button becomes disabled while it has the focus: the keyboard focus isn't lost.
- Ctrl, Alt or Cmd with one of the keys keeps its browser function.
- The remembered values are damaged or can't be stored: the page behaves like a
  first visit and shows no error.
- The remembered position shows no item any more: the canvas fits the screen.
- An agent changes its addition while Voice or Text is chosen: its card follows.
- An agent in a collapsed community is hidden but counted in the announcement.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The v2 studio bar MUST offer Structure, Voice and Text next to the
  title, with Structure as the default. Voice and Text MUST have the tooltips
  "Highlights agents with a voice addition" and "Highlights agents with a text
  addition".
- **FR-002**: In Voice and Text, agents without that addition MUST fade, but
  their names MUST stay readable (WCAG 2.2 AA contrast). Communities and lines
  MUST NOT change. A selected agent MUST keep its full selection marking.
- **FR-003**: Each change of the view by the editor MUST be announced once, with
  the number of agents that have the addition and the number of all agents.
- **FR-004**: A toolbar at the bottom left of the canvas MUST offer Show outline,
  Zoom out, the level in percent, Zoom in and Fit to screen. It MUST replace the
  default zoom buttons and the Outline button in the studio bar.
- **FR-005**: Zoom in and Zoom out MUST change the level by 10 percentage points
  between 20 and 200 percent and MUST be disabled at their limit. Fit to screen
  MUST NOT go above 100 percent.
- **FR-006**: While the canvas has the focus, +, -, 0 and F MUST zoom in, zoom
  out, go to 100 percent and fit. They MUST do nothing in a text field, outside
  the canvas or together with Ctrl, Alt or Cmd.
- **FR-007**: The outline MUST stay at the left of the canvas and start closed.
  Esc in it MUST close it and return the focus to its button.
- **FR-008**: A minimap at the bottom right MUST show the communities and the
  visible part, and mark selected, unreachable and invalid communities. A click
  or drag MUST move the canvas. It MUST be hidden from assistive technology.
- **FR-009**: On a small canvas the minimap MUST be hidden. Toolbar, legend and
  minimap MUST never cover each other.
- **FR-010**: View, zoom and position MUST be restored for the same user in the
  same browser. A first visit, or values that can't be used, MUST give Structure
  and fit the screen. Saving many card positions MUST NOT remove them. When the
  canvas changes its size, zoom and position MUST stay once the editor has
  changed them or they were restored; until then everything MUST fit again.
- **FR-011**: View settings MUST stay in the browser. They MUST NOT reach the
  server, a draft or a log, and MUST NOT mark the configuration as changed.
- **FR-012**: All controls except the minimap MUST work with the keyboard, with
  visible focus and a clear name. Both themes MUST meet WCAG 2.2 AA. With
  reduced motion nothing may be animated.
- **FR-013**: Today's page and its graph MUST NOT change. The feature MUST NOT
  add an API, permission or server data. The documentation MUST describe the
  controls in text with a table of the keys.

### Key Entities

- **Remembered view**: the chosen view, the zoom and the position, for one user
  in one browser. It contains no names and no configuration.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For every combination of additions, exactly the agents without the
  chosen addition fade.
- **SC-002**: With 50 communities and 200 agents, every zoom step, view change
  and minimap jump shows its result within 200 ms.
- **SC-003**: After a reload at the same window size, view and zoom level are
  equal and the position differs by at most one pixel.
- **SC-004**: One keyboard-only journey (change the view, zoom to a limit, fit,
  open and close the outline) succeeds in both themes.

## Assumptions

- The images in #162 show the layout and character to match, not measurements,
  names or numbers. Legend and cards keep the content of #136.
- The mark on an agent card and its accessible name still say whether it has an
  addition, so fading is never the only sign.
- "The canvas has the focus" includes a focused card or group, the toolbar and
  the canvas itself.
- The canvas is small when the minimap would not fit beside the toolbar and
  below the legend.
- The outline isn't remembered; it starts closed on each visit.
- The toolbar button replaces the Outline button that FR-005 of #136 put in the
  studio bar.
- #151, which changes the same studio bar, is merged.
- Out of scope, with owners: canvas, cards, legend and outline content (#136),
  Add, Test agent and warnings bar (#151), prompt stacks (#163) and the keyboard
  help dialog (#134).
