# Feature Specification: Focused buttons and cards stay clear of the Studio minimap

**Issue**: [#415](https://github.com/PerfectThymeTech/allegro/issues/415), the
source of the behavior below

**Observed behavior**: In Agent Studio, the keyboard reaches a **Collapse**
button behind the minimap. **Fit to screen** can leave a card behind the
minimap. If a colleague and a connection share an ID, removing one handover can
remove the other.

**Expected behavior**: What has the focus is visible, **Fit to screen** keeps
every card clear of the toolbar and the minimap, and only the confirmed handover
goes.

```sdd-scope
{
  "repair": true,
  "expected": "Whatever gets the keyboard focus on the Studio canvas is visible, Fit to screen puts no card behind the toolbar or the minimap, and removing a handover removes only the confirmed row.",
  "source": {
    "kind": "spec",
    "revision": "9f77146fdbed31d1bbe933fe054e21794129e988",
    "reference": "specs/162-studio-lenses-zoom/spec.md#FR-012",
    "authority": "Approved and merged spec of issue 162: all controls except the minimap work with the keyboard, with visible focus. Issue 415 reports where this fails and adds the other two defects."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors see the canvas move for a focused button and a different place after Fit to screen."},
    "intentChanged": {"value": "no", "fact": "Issue 415 and the approved specs 162 and 164 already ask for this behavior."},
    "interaction": {"value": "yes", "fact": "The canvas also moves for a focused button, an opened legend can close, and Fit to screen leaves room for the minimap."},
    "interface": {"value": "no", "fact": "No API, message or contract changes; the changed event argument stays inside the page."},
    "data": {"value": "no", "fact": "No stored field or format changes; the draft only loses the row that was confirmed."},
    "access": {"value": "no", "fact": "Sign-in, roles and the editor check before a removal are untouched."},
    "security": {"value": "no", "fact": "A row is still looked up in the editor's own draft and refused when it is not there."},
    "privacy": {"value": "no", "fact": "Nothing is newly kept, sent or logged."},
    "breaking": {"value": "no", "fact": "Existing drafts and configurations work as before."},
    "destructive": {"value": "no", "fact": "Nothing more is deleted than before; the wrong row is no longer removed."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-button-behind-minimap-issues` | **Created**: 2026-12-27 | **Status**: Draft

**Restores**: FR-012 and scenario 3 of user story 2 in
[spec 162](../162-studio-lenses-zoom/spec.md), and FR-004 and FR-005 in
[spec 164](../164-studio-handovers-tab/spec.md)

Visual decision: as in the image of pull request #438: after Fit to screen every card is above or left of the minimap; colors, texts and controls stay as they are

Diagram decision: not required

## User Story 1 - Work on the canvas without hidden parts (Priority: P1)

As an editor, I want to see what I have focused and remove only what I
confirmed, so that I don't work blind or lose a handover.

1. **Given** a **Collapse** button behind the minimap, **When** it gets the
   keyboard focus, **Then** all of it is visible and the zoom stays.
2. **Given** a window of 1280 × 720 pixels, **When** the editor chooses **Fit to
   screen**, **Then** no card is behind the toolbar or the minimap.
3. **Given** a colleague and a connection with the same ID, **When** the editor
   removes one of them, **Then** the other stays.

## Requirements

- **FR-001**: A button that gets the keyboard focus on the canvas MUST be fully
  visible, clear of the toolbar, the legend and the minimap. The zoom MUST stay.
  An opened legend closes if it leaves too little room. A card that already
  shows a part of itself stays where it is; a card that shows nothing moves.
- **FR-002**: After **Fit to screen**, no card may be behind the toolbar or the
  minimap, unless the configuration is too large for that at 20 percent zoom.
- **FR-003**: Removing a handover MUST remove the confirmed row and no other.

## Success Criteria

- **SC-001**: The tests for FR-001 to FR-003 fail without the fix and pass with it.

Out of scope: new controls, texts or colors, and other parts of the Studio.
