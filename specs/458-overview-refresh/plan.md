# Implementation Plan: The Overview refreshes on time while the page keeps rendering

**Branch**: `copilot/test-browser-stop-losing-refresh-overview` | **Date**: 2026-12-27 | **Spec**: [#458](spec.md)

## Summary

`CallerInterval` restarts its timer whenever `onTick` changes, and every render
of the page passes a new `onTick`. The timer now keeps running, and each tick
calls the latest one.

Rationale: The timer is the one place that all repeating checks share, so the correction there needs no change on any page.

Checks: The regression test fails before the fix and passes after it, the two unstable tests run 20 times each under CPU load, the browser tests of the pages with the timer pass, and so do ci.py check and ci.py quick; Project checks run the complete suite.

Evidence: {"track":"lightweight","reason":"Internal repair of one documented requirement","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`; the timer is a small React component
in `components/configuration_graph.py`. No new dependency, setting or event.

## Design

- **Timer** (`INTERVAL_CODE`; FR-001 to FR-003): the latest `onTick` goes into a
  ref after each render. The effect with the timer depends only on `seconds`,
  `visibleOnly` and whether there is an `onTick`. `callerVisibleInterval`, which
  handles a hidden page, stays as it is. `Interval` also imports `useRef`.
- **Test** (`tests/gallery.py`, `tests/browser/test_display.py`; SC-001): the
  fixture gallery gets a check of each kind, always and only while visible, and a
  button that renders them again. The test uses the browser's test clock.

| Alternative | Why not |
| --- | --- |
| Keep `onTick` stable on each page | Reflex creates it with each render, so every page would need its own workaround |
| Render **Live now** apart from the other cards | Corrects only the Overview, and any other render would still restart the timer |
| Longer waits or repeats in the tests | Hides the fault, which people on the page have too |

## Constitution Check

Checked before and after the design.

- **III**: `docs/management-frontend.md` already describes the refresh every 60
  seconds; `docs/testing.md` names the new test.
- **IX**: the test comes first, and the ledger records that it fails without the fix.
- **X, XI**: the ledger names the decision and who made it. Nothing merges before
  a person approves it.
- **XIII, XIV**: the change stays in this feature. Separate agents review it, and
  a person merges it.
- **XVI**: one ref, no new abstraction.
- Not affected: I, II, IV, V, VI, VII, VIII, XV, XVII, XVIII.

## Rollback

Revert the pull request. No data or configuration needs to be restored; the cards
then stop refreshing again.
