---
feature: 136-agent-studio-canvas
gate: clarify
round: 1
status: answered
presentation_id: P136-C1
---

# Open questions: clarify round 1

Presentation ID: **P136-C1**. Answer in one pull request comment that starts
with `@copilot`, for example: `@copilot P136-C1 Q1: A, Q2: yes, Q3: A, Q4: A`.
Omitted items stay open. The defaults already decided in #136 aren't repeated here.

## Ready

## Q1: Visual structure

**Question:** Should the page read as the images in #136 show: studio bar on top, canvas on the left with groups that contain agent cards, legend at the top right, and the inspector on the right? (FR-001 to FR-004)

Why it matters: This decides what an editor sees first and how the parts connect.

**Recommended:** Option A: The images describe it completely, and a reader sees the flow from Welcome through Routing to the communities and Goodbye at a glance.

| Option | Description |
| --- | --- |
| A | As in the images: bar, canvas, legend top right, inspector on the right |
| B | Inspector below the canvas, as today |
| C | Inspector on the left, canvas on the right |

Depends on: none. Covers: FR-001, FR-002, FR-003, FR-004.

## Q2: Diagram

**Question:** Does the documentation need a new diagram for this page? (docs)

Why it matters: A new diagram has to be kept up to date with the page.

**Recommended:** Option B: The canvas is itself the picture of the flow, and the existing frontend diagrams don't change.

| Option | Description |
| --- | --- |
| A | Yes, add a diagram of the page and its selection flow |
| B | No, describe it in text |

Depends on: none. Covers: documentation.

## Q3: Outline position

**Question:** Where should the outline of all items be, since the images don't show it? (FR-005, FR-006)

Why it matters: Screen-reader users select items there, and it shares space with the canvas.

**Recommended:** Option A: It stays one step away and doesn't take canvas space from others.

| Option | Description |
| --- | --- |
| A | In a panel at the left of the canvas, opened and closed with an "Outline" button in the studio bar, closed at first |
| B | Always visible at the left of the canvas |
| C | In the inspector, only when nothing is selected |

Depends on: none. Covers: FR-005, FR-006.

## Q4: Narrow window without a selection

**Question:** Below 960 px, how should an editor reach "Add a community" and Tools, which the inspector shows when nothing is selected? (FR-005, FR-007)

Why it matters: A drawer that opens only on selection would hide both.

**Recommended:** Option A: It keeps everything editable with one extra control.

| Option | Description |
| --- | --- |
| A | An "Add and tools" button in the studio bar opens the drawer without a selection |
| B | The drawer is open at first and covers the canvas |
| C | Show both below the canvas on narrow windows |

Depends on: none. Covers: FR-005, FR-007.
