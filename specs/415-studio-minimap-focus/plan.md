# Implementation Plan: Focused buttons and cards stay clear of the Studio minimap

**Branch**: `copilot/fix-button-behind-minimap-issues` | **Date**: 2026-12-27 | **Spec**: [#415](spec.md)

## Summary

The fix was written before this plan and is already on the branch; this plan
describes it and doesn't change it. The canvas now moves for a focused button
too, **Fit to screen** measures the toolbar and the minimap instead of using
fixed margins, and a handover is found by its kind and ID instead of its ID
alone.

Rationale: Each repair is where the fault is: the canvas code decides what counts as visible and how much room a fit leaves, and the page's event decides which row it removes.

Checks: The new browser test and the new unit test fail without the fix and pass with it, both changed test files and `ci.py check` pass, and Project checks run the complete suite in CI.

Evidence: {"track":"standard","reason":"interaction","required":["spec","ledger","scope","expected outcome","requirement link","visual decision","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`, with the canvas in JavaScript
strings on React Flow; pytest with Playwright. No new dependency, setting,
stored field or log event.

## Design

Flow: Focus an item; if a button isn't fully visible, or nothing of a card shows, the canvas moves it to the middle at the same zoom. Choose Fit to screen; the canvas measures the toolbar and the minimap and fits all cards beside them. Confirm a removal; the row with that kind and ID goes.

Layout: Cards end above or left of the minimap, whichever shows them larger, and always above the toolbar. On a small canvas the space for the legend goes first. A hidden minimap takes no space.

Reading order: Unchanged; cards keep their places relative to each other, and the focus order stays the same.

Accessible use: Keys, names and contrast stay the same. A focused button is fully visible (WCAG 2.2, 2.4.7 and 2.4.11). If an opened legend leaves too little room, it closes.

- `studioUncover` (FR-001) replaces React Flow's own panning, which is off
  because it centers the wrong place for agents inside a community.
- `studioFit` (FR-002) runs for the button and for the first fit. Below 20
  percent zoom a very large configuration can still be partly covered.
- `HandoversState.remove(kind, identifier)` (FR-003) serves the dialog and the
  direct button.

The [research](research.md) has the causes and the rejected alternatives.

## Constitution Check

No violations, except the order named under X.

- **III**: `docs/management-frontend.md` describes the new behavior.
- **IX**: the tests were seen to fail without the fix, on a commit that takes
  only the fix out. One existing test now focuses its card directly, because the
  way through the **Collapse** button can move the canvas.
- **X, XI**: the code came before this spec, because the pull request was first
  exempted. The approval therefore covers code that exists, and nothing is
  merged before it.
- **XIII, XIV**: the change stays in this feature and the management app.
  Separate agents review it, and a person merges it.
- **XVI**: no new abstraction beyond one helper that measures the covering parts.
- **XVII**: the keyboard journey is restored; see *Accessible use* above.
- Not affected: I, II, IV to VIII, XV, XVIII.

## Project Structure

```text
code/management/management_app/components/studio.py                  # uses the new fit; own panning off
code/management/management_app/components/studio_view.py             # studioParts, studioFit, studioUncover
code/management/management_app/pages/studio_inspector/handovers.py   # remove by kind and ID
code/management/tests/browser/test_studio.py                         # focus and fit; one adjusted test
code/management/tests/unit/test_handover_rows.py                     # shared ID
docs/management-frontend.md                                          # behavior of the canvas
```

## Rollback

Revert the fix. No data or configuration needs to be restored; the three defects
return.
