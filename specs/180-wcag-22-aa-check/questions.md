---
feature: 180-wcag-22-aa-check
gate: clarify
round: 1
status: answered
presentation_id: P180-C1
---

# Open questions: clarify round 1

Presentation ID: **P180-C1**

**Answered** on 2026-12-28 in [one comment](https://github.com/PerfectThymeTech/allegro/pull/509#issuecomment-8162999294).
Copilot decided the answers under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted them from his account. They aren't personal decisions by him.

Five decisions need a person before I can plan. Answer them in one comment on the pull request. To accept
all recommendations: `@copilot P180-C1 Q1: A, Q2: A, Q3: A, Q4: A, Q5: A`

You can answer only some of them; the others stay open. A short answer of up to five words is fine too,
and `defer Q2: <reason>` puts a question off. In a live session, answer in the chat. These answers don't
approve the implementation; I ask for that later.

## Ready

## Q1: Moving cards without dragging

**Question:** How should a person move a card in Agent Studio without dragging it? (FR-003, SC-003)

Why it matters: Today a card moves only by dragging, not with clicks and not with the arrow keys. The issue asks for a way without dragging, but also for only small changes in the look, and any such way is a new control.

**Recommended:** Option A: It keeps the function and meets the criterion with four small buttons in one place.

| Option | Description |
| --- | --- |
| A | Add four small Move buttons (up, down, left, right) to the inspector of the selected community or agent |
| B | Cards can't be moved any more in v2; the automatic layout places them. This takes a function away |
| C | Leave it as a named exception in the test, and open a separate issue. The criterion stays unmet until then |
| Short | Provide a different short answer (5 words or fewer) |

**Answer:** [A](https://github.com/PerfectThymeTech/allegro/pull/509#issuecomment-8162999294). One step is one distance of the canvas grid. This is the third task.

Depends on: nothing. Covers: FR-003, SC-003 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/1b6dad5e91bce2b6db16804fb19d3fb91fdb0e83/specs/180-wcag-22-aa-check/spec.md#functional-requirements).

Scope: Cards on the Agent Studio canvas in v2; the legacy page stays. Premises: Measured on 28 December: arrow keys don't move a card; Positions are personal and stay in the browser; WCAG 2.5.7 asks for a way with single clicks, so the keyboard alone wouldn't be enough. Consequences: A and B need a third task beside the one or two that the issue plans; C needs none.

## Q2: Moving the view without dragging

**Question:** How should a person see another part of a zoomed-in Agent Studio canvas without dragging it? (FR-003, SC-003)

Why it matters: The minimap moves the view with a click, but it is hidden when the canvas is small, which was so in my test at 1440 px and at 320 px. A choice in the outline opens the settings but doesn't move the view.

**Recommended:** Option A: It adds no control, works at every size, and shows what the person just chose.

| Option | Description |
| --- | --- |
| A | Choosing an item in the outline also moves it into view, at the same zoom |
| B | Add four buttons to the canvas toolbar that move the view |
| C | Nothing: Fit to screen, then zooming in again, is enough |
| Short | Provide a different short answer (5 words or fewer) |

**Answer:** [A](https://github.com/PerfectThymeTech/allegro/pull/509#issuecomment-8162999294).

Depends on: nothing. Covers: FR-003, SC-003 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/1b6dad5e91bce2b6db16804fb19d3fb91fdb0e83/specs/180-wcag-22-aa-check/spec.md#functional-requirements).

Scope: View of the Agent Studio canvas in v2. Premises: The minimap is hidden on a canvas below 600 x 420 px; Measured on 28 December: a choice in the outline leaves the view where it is. Consequences: A changes what a choice in the outline does. B adds four controls to a toolbar that is already tight at 320 px.

## Q3: Size of items on the canvas

**Question:** May the check measure the items on the Agent Studio canvas at 100 percent zoom instead of the zoom at which the page opens? (FR-002, FR-005, SC-002)

Why it matters: Everything on the canvas shrinks with the zoom. The page opened at 66 percent at 1440 px and at 24 percent at 320 px in my test, so a button of 24 px was 16 px and 6 px. All other controls I measured are large enough or far enough from others.

**Recommended:** Option A: A person can zoom in, and the outline opens the same settings with controls of full size. Buttons that stay 24 px at every zoom would cover the small cards.

| Option | Description |
| --- | --- |
| A | Yes: measure them at 100 percent, and name this as an exception with its reason in the test |
| B | No: the buttons on the cards stay 24 px at every zoom, although they then cover part of small cards |
| C | No: the page opens at 100 percent, so that only a part of a larger configuration is visible |
| Short | Provide a different short answer (5 words or fewer) |

**Answer:** [A](https://github.com/PerfectThymeTech/allegro/pull/509#issuecomment-8162999294). The reason is an exception in the test.

Depends on: nothing. Covers: FR-002, FR-005, SC-002 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/1b6dad5e91bce2b6db16804fb19d3fb91fdb0e83/specs/180-wcag-22-aa-check/spec.md#functional-requirements).

Scope: Cards, their buttons and their connection points on the canvas. Premises: At 100 percent the button on a card is exactly 24 x 24 px; The connection points are 10 px, and the dialog for a new connection does the same, so A names them as an exception too. Consequences: Decides whether the size rule holds for the canvas at every zoom or at 100 percent.

## Q4: Test with a real screen reader

**Question:** Who does the test with a real screen reader, and must it be done before the merge? (FR-008, SC-007)

Why it matters: The issue rules such tests out, but your later comment asks for one: the theme button's new name must be heard. I have no screen reader here, so I can't do it or confirm it.

**Recommended:** Option A: It is one key press for a person, and the result is then recorded with the change.

| Option | Description |
| --- | --- |
| A | You, or someone you name, does it on this pull request before the merge. I say when it is ready, and record date, browser, screen reader and result |
| B | After the merge, in a separate issue. This pull request then doesn't cover that comment |
| C | Not at all: an automated check that the name changes and the focus stays is enough |
| Short | Provide a different short answer (5 words or fewer) |

**Answer:** [B](https://github.com/PerfectThymeTech/allegro/pull/509#issuecomment-8162999294), but as an open point of [#297](https://github.com/PerfectThymeTech/allegro/issues/297), not a separate issue. One automatic check here shows that the theme button's name changes and the focus stays.

Depends on: nothing. Covers: FR-008, SC-007 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/1b6dad5e91bce2b6db16804fb19d3fb91fdb0e83/specs/180-wcag-22-aa-check/spec.md#functional-requirements).

Scope: Only check 2 in the quickstart of #117: the theme button. Premises: The issue text excludes tests with a real screen reader; The later comment of the same maintainer adds this one. Consequences: With A the merge waits for a person's result; the other work doesn't.

## Q5: Opened menus and dialogs

**Question:** Which menus and dialogs should the check open, besides measuring each page as it loads? (FR-001, FR-002, FR-004)

Why it matters: The issue says that a menu or a dialog must not cover the focus, but also that each page loads once and the test stays short. Opening everything on every page would make it long.

**Recommended:** Option A: It covers what appears on every page, once, and leaves the rest to the checks of the single pages.

| Option | Description |
| --- | --- |
| A | Only the shared ones, once per theme and width: account menu, sidebar menu at 320 px, search, notifications and the session warning |
| B | None: only the pages as they load |
| C | Also each page's own menus and dialogs |
| Short | Provide a different short answer (5 words or fewer) |

**Answer:** [A](https://github.com/PerfectThymeTech/allegro/pull/509#issuecomment-8162999294).

Depends on: nothing. Covers: FR-001, FR-002, FR-004 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/1b6dad5e91bce2b6db16804fb19d3fb91fdb0e83/specs/180-wcag-22-aa-check/spec.md#functional-requirements).

Scope: The one browser check of all pages. Premises: Measured on 28 December in the light theme: on the ten pages as loaded, Tab reached no control that was completely covered; The session warning is fixed at the bottom right, so it can cover controls. Consequences: Decides what the check proves and how long it runs.

## Blocked

None.

## Settled

Q1 to Q5, as answered above.

<!-- Frozen record of this presentation; don't edit. -->

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "commit:1b6dad5e91bce2b6db16804fb19d3fb91fdb0e83",
    "presentation_id": "P180-C1",
    "ready_ids": [
      "Q1",
      "Q2",
      "Q3",
      "Q4",
      "Q5"
    ],
    "prior_ids": []
  },
  "status": {
    "Q1": "ready",
    "Q2": "ready",
    "Q3": "ready",
    "Q4": "ready",
    "Q5": "ready"
  },
  "options": {
    "Q1": {
      "A": "Add four small Move buttons (up, down, left, right) to the inspector of the selected community or agent",
      "B": "Cards can't be moved any more in v2; the automatic layout places them. This takes a function away",
      "C": "Leave it as a named exception in the test, and open a separate issue. The criterion stays unmet until then"
    },
    "Q2": {
      "A": "Choosing an item in the outline also moves it into view, at the same zoom",
      "B": "Add four buttons to the canvas toolbar that move the view",
      "C": "Nothing: Fit to screen, then zooming in again, is enough"
    },
    "Q3": {
      "A": "Yes: measure them at 100 percent, and name this as an exception with its reason in the test",
      "B": "No: the buttons on the cards stay 24 px at every zoom, although they then cover part of small cards",
      "C": "No: the page opens at 100 percent, so that only a part of a larger configuration is visible"
    },
    "Q4": {
      "A": "You, or someone you name, does it on this pull request before the merge. I say when it is ready, and record date, browser, screen reader and result",
      "B": "After the merge, in a separate issue. This pull request then doesn't cover that comment",
      "C": "Not at all: an automated check that the name changes and the focus stays is enough"
    },
    "Q5": {
      "A": "Only the shared ones, once per theme and width: account menu, sidebar menu at 320 px, search, notifications and the session warning",
      "B": "None: only the pages as they load",
      "C": "Also each page's own menus and dialogs"
    }
  }
}
```
