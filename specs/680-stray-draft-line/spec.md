# Feature Specification: The state of the draft no longer shows above the page title

**Issue**: [#680](https://github.com/PerfectThymeTech/allegro/issues/680)

**Observed behavior**: Whenever a draft is open in the new console, a plain line such
as "Draft R17 · 1 change" stands above the page title and pushes the page down. The
header already shows the same text. While a page loads, the word "Loading" stands
beside the turning wheel, in the new and in the old console.

**Expected behavior**: Nobody sees these two texts. A screen reader still announces
each of them once. The header stays the only place that shows the state of the draft.

```sdd-scope
{
  "repair": true,
  "expected": "With an open draft, only the header shows its state; the line above the page title takes no visible space and stays available to a screen reader. The word Loading is hidden in the same way.",
  "source": {
    "kind": "spec",
    "revision": "commit:d929c7479510ab9a566e45bbaa8c79d408633d0f",
    "reference": "specs/129-per-user-drafts/spec.md#FR-006",
    "authority": "Approved and merged spec of issue 129: a draft uses only the existing places in the header, a pill followed by Review and publish. The issue asks for the same for the word Loading, which was marked as text for screen readers only."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only whether two existing texts for screen readers can also be seen differs."},
    "intentChanged": {"value": "no", "fact": "Spec 129 already allows the state of the draft only in the header, and both texts were already marked as text for screen readers."},
    "interaction": {"value": "no", "fact": "No control, key, focus, text or announcement changes; two texts shown by mistake go away."},
    "interface": {"value": "no", "fact": "No API, server event or contract changes."},
    "data": {"value": "no", "fact": "Nothing is stored or read in another way."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "Only the look of two fixed texts changes."},
    "privacy": {"value": "no", "fact": "No personal data is shown, sent or logged."},
    "breaking": {"value": "no", "fact": "Every page and control works as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous look."}
  }
}
```

**Feature Branch**: `copilot/fix-stray-draft-line-issue`
**Created**: 2026-12-31
**Status**: Draft
**Input**: "[Bug]: A stray line with the state of the draft shows above the page title"
**Restores**: FR-006 of [`specs/129-per-user-drafts`](../129-per-user-drafts/spec.md)

## What was observed

Measured in the browser. The state of the draft was checked on Channels, Agent Studio
and Overview, in both themes and in windows 1440, 950 and 320 pixels wide:

| Text | Where | Result |
| --- | --- | --- |
| State of the draft | new console, all 18 combinations | visible, and the title stands 24 pixels too low |
| "Loading" | new and old console, 5 pages each | visible, 57 by 24 pixels |

Both texts are marked as text for screen readers only, but the mark they use has no
effect anywhere in the console. No other text uses this mark.

## Clarifications

### Session 2026-12-31

- Q: Do three harmless names without a style also count as "a class that isn't
  defined"? → A: No. Only names that are meant to change the look count, so
  `allegro-size-default`, `allegro-chip-default` and `nodrag` stay as they are
  (Q1, FR-005; @marvinbuss, [comment](https://github.com/PerfectThymeTech/allegro/pull/681#issuecomment-8255831761)).
- Q: In a very narrow window the header itself is higher with a draft. How is "doesn't
  push the page down" measured there? → A: From the header to the title. The higher
  header has another cause and isn't part of the issue (agent decision Q2).

## User Scenarios & Testing

### User Story 1 - No stray text on the page (Priority: P2)

As an editor with an open draft, I want to see its state only in the header, so that
the page starts with its title and nothing looks like a mistake.

**Independent Test**: Save a change so that a draft is open, then look above the page
title and read the page with a screen reader.

**Acceptance Scenarios**:

1. **Given** an open draft in the new console, **When** the user opens a page,
   **Then** nothing stands between the header and the page title, and the title is as
   close to the header as without a draft.
2. **Given** the same, **When** a screen reader reads the page, **Then** the state of
   the draft is still there as a status, and is announced once.
3. **Given** a page still waits for the session, **When** the user looks at it,
   **Then** only the turning wheel is seen, and a screen reader finds one status named
   "Loading".
4. **Given** the light or the dark theme and a wide or a narrow window, **When** the
   user looks at either text's place, **Then** scenarios 1 to 3 hold.

### Edge Cases

- The old console is still the released one. Two of its pages, Dashboard and Test,
  don't know the console's way of hiding text yet. "Loading" is hidden there too.
- After a draft is published, the result still shows where it does today.
- Without a draft there is no text to hide, and the page stays as it is.
- In a window 320 pixels wide, the state of the draft and **Review** put the help button
  of the header in a second row, so the header is 20.5 pixels higher than without a
  draft. The stray line doesn't cause this, and it stays as it is.

## Requirements

### Functional Requirements

- **FR-001**: The state of the draft above the page title MUST take no visible space
  and MUST NOT move the page. The header MUST stay the only place that shows it.
- **FR-002**: The word "Loading" shown while a page waits for the session MUST take no
  visible space, on every page of the new and of the old console.
- **FR-003**: Both texts MUST stay available to a screen reader, each once as a status.
- **FR-004**: Both texts MUST use the way of hiding text that the rest of the console
  uses.
- **FR-005**: No other place in the console may use a style name that is meant to
  change the look but isn't defined. Names that only say "standard size"
  (`allegro-size-default`, `allegro-chip-default`) and the marker that the graph
  library reads (`nodrag`) don't count and stay as they are.

## Success Criteria

- **SC-001**: With an open draft, the page title is as close to the header as without
  one, in both themes and in windows 1440, 950 and 320 pixels wide.
- **SC-002**: Neither text can be seen on any page of the console, and the browser
  still offers each of them to a screen reader exactly once.
- **SC-003**: A browser test of each text fails before the repair and passes after it.
- **SC-004**: A search of the console finds no use of the mark without an effect any more.

## Assumptions

- The texts, the header and the turning wheel stay as they are.
- "Announced once" is checked through what the browser offers to a screen reader. The
  tests can't check speech.

Visual decision: nothing is added; two texts shown by mistake go away, so a page reads header first, then its title
Diagram decision: not required
