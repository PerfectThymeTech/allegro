# Feature Specification: Check all pages of Console v2 for WCAG 2.2 AA

**Issue**: [#180](https://github.com/PerfectThymeTech/allegro/issues/180)

**Observed behavior**: The colors and the focus ring were checked for WCAG 2.1 AA, and
each page checked its own controls. Nobody has checked all pages together for what is new
in 2.2. Four smaller checks and corrections of the theme (#117) are also still open.

**Expected behavior**: One check covers every page of Console v2 in both themes. What it
finds is fixed, the open points are closed except the test with a real screen reader, which follows
after the merge, and code and documents name WCAG 2.2 AA.

```sdd-scope
{
  "repair": false,
  "expected": "On every Console v2 page, the sign-in page and the shell, in both themes, the focus is never completely covered, every control can be hit, everything that can be dragged also works without dragging, and the open automatic checks of the theme are done.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "People who use the keyboard, touch or a pointer see and use the corrections."},
    "intentChanged": {"value": "yes", "fact": "The console is held to the criteria that are new in WCAG 2.2, which no spec required for all pages before."},
    "interaction": {"value": "yes", "fact": "Size, distance and scroll position of controls may change. Agent Studio gets four Move buttons, and a choice in its outline moves the item into view."},
    "interface": {"value": "no", "fact": "No request, answer, setting or route changes."},
    "data": {"value": "no", "fact": "No stored field or format changes. Card positions stay in the browser as today."},
    "access": {"value": "no", "fact": "Sign-in, roles and ownership checks stay the same; their pages are only checked."},
    "security": {"value": "no", "fact": "No trust boundary changes."},
    "privacy": {"value": "no", "fact": "No personal data is read, stored or shown in a new way. The checks use synthetic data."},
    "breaking": {"value": "no", "fact": "Nothing outside the console depends on size, distance or scroll position."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/check-wcag-2-2-aa-compliance` | **Created**: 2026-12-28 | **Status**: Draft

**Input**: "[Feature]: Console v2 · Check all pages for WCAG 2.2 AA", with the scope that
@marvinbuss added in the issue comments (deferred from #177)

Visual decision: The look stays. Existing controls change only in size, distance and scroll margin, in the shared components or the theme. The one new part is a row of four small **Move** buttons (left, up, down, right) with the look of the existing small icon buttons, in the inspector of the selected community or agent, below its name and labels and above its tabs.
Diagram decision: not required

Acceptance scenarios: the numbered cases under the four user stories below cover the focus, the size, moving and finding a card without dragging, the first background, the main button of the session warning, the theme button and the documents.

## Clarifications

### Session 2026-12-28

All five answers come from [one comment](https://github.com/PerfectThymeTech/allegro/pull/509#issuecomment-8162999294)
to `P180-C1`. Copilot decided them in the maintainer's local project under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
and posted them from his account. They aren't personal decisions by him.

- Q1: How should a person move a card in Agent Studio without dragging it? → A: With four small **Move**
  buttons in the inspector of the selected community or agent. One step is one distance of the
  canvas grid. This is the third task (FR-003, SC-003).
- Q2: How should a person see another part of a zoomed-in canvas without dragging it? → A: A choice in the
  outline also moves the item into view, at the same zoom (FR-003, SC-003).
- Q3: May the check measure the items on the canvas at 100 percent zoom? → A: Yes, with the reason as an
  exception in the test (FR-002, FR-005, SC-002).
- Q4: Who does the test with a real screen reader, and when? → A: It comes after the merge, as an open point of
  [#297](https://github.com/PerfectThymeTech/allegro/issues/297). Here, one automatic check shows that the
  theme button's name changes and the focus stays (FR-008, SC-007).
- Q5: Which menus and dialogs should the check open? → A: The shared ones, once per theme and width: account
  menu, sidebar menu at 320 px, search, notifications and the session warning (FR-001, FR-002, FR-004).

## User Scenarios & Testing

### User Story 1 - Always see the focus (Priority: P1)

As a person who uses the keyboard, I always see where the focus is, also below the top bar
and next to fixed headers.

**Why this priority**: Without a visible focus, a keyboard user can't tell what Enter will do.

**Independent Test**: Move through each page with Tab in both themes, at 1440 px and at 320 px,
and look at each focused control.

**Acceptance Scenarios**:

1. **Given** any Console v2 page in either theme, **When** the focus moves through it with
   Tab, **Then** the focused control is never completely covered by the top bar, a fixed
   header, a menu or a dialog.
2. **Given** a page that is longer than the window, **When** the focus moves to a control
   outside the visible part, **Then** the page scrolls so far that the control can be seen.
3. **Given** the sign-in page, **When** the focus moves through it, **Then** the same is true.

---

### User Story 2 - Hit every control (Priority: P1)

As a person who uses touch or can't aim exactly, I can hit every control and never have to drag.

**Why this priority**: A control that is too small or needs dragging can't be used at all by
some people.

**Independent Test**: Measure every control on each page in both themes and at both widths. Do
everything that dragging does with single clicks.

**Acceptance Scenarios**:

1. **Given** any Console v2 page, **When** its controls are measured, **Then** each one is at
   least 24 × 24 CSS px, or has enough distance to the next one, or is a link inside a text.
2. **Given** a selected community or agent in Agent Studio, **When** the person activates one of
   its **Move** buttons, **Then** the card moves one distance of the canvas grid in that direction,
   the new place is kept as after dragging, and the focus stays on the button.
3. **Given** a zoomed-in canvas, **When** the person chooses an item in the outline that isn't
   in view, **Then** the canvas shows the item at the same zoom.
4. **Given** anything else in the console that a person can drag, **When** the person only clicks
   or taps, **Then** there is a way to reach the same result.

---

### User Story 3 - Trust the first moment and the main button (Priority: P2)

As a person who chose a theme, I see it from the first moment on the pages before the console,
and the main button in the session warning looks like every other main button.

**Why this priority**: The behavior exists. These checks keep it from breaking unnoticed.

**Independent Test**: Open Login, No access and Role required with each stored choice, and let a
short session show its warning.

**Acceptance Scenarios**:

1. **Given** no stored choice, **When** Login, No access or Role required opens, **Then** the
   first visible background is that of the system's theme.
2. **Given** a stored choice opposite to the system, **When** one of these views opens,
   **Then** the first visible background is that of the stored choice.
3. **Given** the page names the right theme but paints the wrong background first, **When** the
   check runs, **Then** it fails.
4. **Given** a session that ends soon, **When** the warning appears in either theme, **Then**
   its real **Stay signed in** button has the gradient, white text and shadow of a main button.

---

### User Story 4 - Read what is true (Priority: P3)

As a maintainer, I read in code and documents which standard holds, how the graph shows its
states, and that the theme button keeps the focus and says its new name.

**Why this priority**: It changes no behavior but prevents wrong decisions later.

**Independent Test**: Compare the documents with the graph, and run the check of the theme button.

**Acceptance Scenarios**:

1. **Given** the maintained code and documents, **When** a maintainer looks for the standard,
   **Then** they name WCAG 2.2 AA, and the contrast checks of the theme still pass.
2. **Given** the table of graph conventions, **When** it is compared with the graph, **Then** the
   fill of a community follows its kind, and Unreachable and Invalid are badges with the
   icon and text color that the graph shows.
3. **Given** the focused theme button, **When** it is activated, **Then** its name changes and the
   focus stays on it.

### Edge Cases

- A focused control is partly covered: this is allowed in 2.4.11 (AA). Only completely covered fails.
- A control is smaller than 24 px but far enough from others: it passes. A circle of 24 px around its
  center must not meet another control or the circle of another small one.
- A control isn't shown, or can't be reached at a width: it isn't measured there.
- A native text field that can be resized by dragging: the browser provides this, and the text can
  be scrolled without it.
- In Agent Studio the cards shrink with the zoom, so their buttons are smaller than 24 px below
  100 percent. They are measured at 100 percent. The 10 px connection points are an exception,
  because the dialog for a new connection does the same.
- An agent card can't leave its community, neither by dragging nor with a **Move** button. At the edge
  it stays where it is, and the person is told.
- An outline item inside a collapsed community isn't on the canvas. Its community moves into view
  instead.
- Below 960 px the inspector covers the canvas, so a moved card can't be seen until it closes. A short
  text for screen readers says that the card moved.
- Scrolling by touch or with a scroll bar isn't dragging in the sense of 2.5.7.
- The compact density has the smallest controls; the size rule holds there too.

## Requirements

### Functional Requirements

- **FR-001**: On the ten Console v2 pages (Overview, Agent Studio, Channels, Test Lab, Quality,
  Simulated callers, Datasets, Judges, Conversations, Releases), the sign-in page and the shell,
  in both themes, a control that has the focus after Tab MUST NOT be completely covered by the
  top bar, a fixed header, a menu or a dialog (WCAG 2.4.11).
- **FR-002**: On the same pages, every control MUST be at least 24 × 24 CSS px, or have enough
  distance to the next one, or be a link inside a text (WCAG 2.5.8).
- **FR-003**: Everything that a person can do by dragging in the console MUST also be possible
  with single clicks or taps (WCAG 2.5.7). A way with the keyboard alone isn't enough. In Agent
  Studio, four **Move** buttons in the inspector MUST move the selected community or agent by one
  distance of the canvas grid each, within the limits of dragging, and a choice in the outline MUST
  move the item into view at the same zoom.
- **FR-004**: One automated check MUST cover FR-001 and FR-002 for all these pages, in both themes,
  at 1440 px and 320 px. It MUST load each page once per theme and measure everything there, and
  MUST NOT repeat what the check of a single page already proves. Once per theme and width it MUST
  also open the shared menus and dialogs: account menu, sidebar menu (320 px), search,
  notifications and session warning. It measures items on the Agent Studio canvas at 100 percent.
- **FR-005**: What the check finds MUST be fixed in the shared parts or the theme, not on single
  pages, with changes only in size, distance and scroll margin. The two ways without dragging of
  FR-003 are the only other changes. Exceptions MUST be listed in the check with their reason, not
  in the documents.
- **FR-006**: An automated check MUST prove the first visible background of Login, No access and
  Role required, each for the system's theme and for a stored choice opposite to it. It MUST fail
  when the page names the right theme but shows the wrong background first.
- **FR-007**: An automated check MUST prove that the real **Stay signed in** button of the session
  warning has the gradient, white text and shadow of a main button in both themes.
- **FR-008**: An automated check MUST prove that activating the theme button changes its name and keeps
  the focus on it. The test with a real screen reader
  ([check 2 of #117](../117-design-tokens-theme/quickstart.md#manual-checks)) comes after the merge
  as an open point of #297 and isn't part of this change.
- **FR-009**: The table of graph conventions MUST say that the fill of a community follows its kind,
  and MUST describe Unreachable and Invalid as badges with the icon and text color that the
  graph shows.
- **FR-010**: The contrast checks of the theme MUST still pass. Maintained code and documents MUST name
  WCAG 2.2 AA. The specs of earlier features stay as they are.

## Success Criteria

### Measurable Outcomes

- **SC-001**: On all eleven pages, in both themes and at both widths, no focused control is completely
  covered.
- **SC-002**: On all eleven pages, in both themes and at both widths, no control breaks the size rule,
  apart from the exceptions that the check names with a reason.
- **SC-003**: Every action that works by dragging can be done with single clicks or taps.
- **SC-004**: The first visible background is right in all 12 cases: three views, two system themes, with
  and without an opposite stored choice.
- **SC-005**: Each new check fails when the matching flaw is put in on purpose.
- **SC-006**: No maintained code or document names WCAG 2.1 AA any more.
- **SC-007**: After the theme button is activated by click, Enter or Space, its name is the new one and
  it still has the focus.

## Assumptions

- The issue counts the pages of the sidebar as the ten pages. The legacy look isn't checked.
- "The shell" is the top bar, the sidebar and what they open. Its controls are checked on the pages
  that show it.
- The checks use the synthetic data that the existing checks of all pages use.
- The scope comments are newer than the issue text and extend it. The test with a real screen reader,
  where they contradict it, comes after the merge (Q4).
- The **Move** buttons change only what this browser keeps, like dragging. They don't change the draft.
- Out of scope: the legacy look, a redesign, and the other criteria that are new in 2.2 (3.2.6,
  3.3.7, 3.3.8), which don't apply.
