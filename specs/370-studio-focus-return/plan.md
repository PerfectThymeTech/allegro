# Implementation Plan: Focus returns to the card when the Studio inspector closes

**Branch**: `copilot/fix-studio-keyboard-test-issue` | **Date**: 2026-12-26 | **Spec**: [#370](spec.md)

## Summary

Closing the inspector clears the selection, so the server sends new canvas data
at the same moment. `useCallerGraphView` then replaces every node with a new one
that has no measured size. React Flow hides a node without a size until the
browser has measured it again. The inspector has just moved the focus to the
card, and a hidden element loses the focus. Usually the measurement comes first;
on a busy machine it sometimes doesn't.

The fix keeps the size that React Flow already measured when a node's new data
arrives, so the card is never hidden and the focus stays. The inspector's code
is right and doesn't change.

Rationale: The page hides cards it has already measured, so the repair belongs where the nodes are replaced; moving the focus again later would only hide the symptom, and other focused cards would still lose it.

Checks: The regression test fails at both widths before the fix and passes after it, all browser tests of the Studio and the configuration editor pass unchanged, the keyboard test passes 20 consecutive runs with all processors busy, and `ci.py check` and Project checks pass.

Evidence: {"track":"lightweight","reason":"Internal repair of one documented requirement","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`, with the canvas in JavaScript
strings on React Flow (`@xyflow/react` 12.12.0); pytest with Playwright. No new
dependency, setting, stored field or log event.

## Design

- **Fix** (`useCallerGraphView`): when new nodes arrive, copy `measured` from
  the current node with the same ID. New nodes have none and are measured as
  before. If a card's size changes, React Flow's size observer still reports it.
  FR-001 and FR-002 follow for both canvases that use this function.
- **Regression test**: a script loaded with the page lets the test hold back
  React Flow's size measurements, as a busy machine does. The test opens the
  agent by keyboard, holds the measurements, closes the inspector, waits until
  the card shows the new data, and expects the card to be visible and focused.
  It uses no delay or retry.

| Alternative | Why not |
| --- | --- |
| Focus the card again once it is visible | Treats the symptom, needs an observer, and can take the focus from where the user has moved it |
| Make the test wait for a visible state | The page is wrong, not the test: a user loses the focus |
| Give each node a fixed width and height | Changes the server's data, and a folded community would need its own size |

## Constitution Check

Checked before and after the design; no violations.

- **III**: no documented behavior, setting or flow changes, so no page in `docs/`
  changes.
- **V**: the change stays in the Reflex application.
- **IX**: the regression test is committed and seen to fail before the fix. No
  existing test changes.
- **X, XI, XIII, XIV**: human approval comes before any test or code. The change
  stays in this feature. Separate agents review it, and a person merges it.
- **XVI**: one small change in one function, with no new abstraction.
- **XVII**: the keyboard journey is restored; keys, focus order, names and
  contrast stay the same, and the existing accessibility tests still apply.
- Not affected: I, II, IV, VI, VII, VIII, XV, XVIII.

## Project Structure

```text
code/management/management_app/components/configuration_graph.py   # keep the measured size
code/management/tests/browser/test_studio.py                       # regression, at the end
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored; the focus
is lost now and then again.
