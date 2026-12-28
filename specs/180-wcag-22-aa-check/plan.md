# Implementation Plan: Check all pages of Console v2 for WCAG 2.2 AA

**Branch**: `copilot/check-wcag-2-2-aa-compliance` | **Date**: 2026-12-28 | **Spec**: [#180](spec.md)

## Summary

One browser check of all pages, two extended checks of the theme, and a way without
dragging in Agent Studio. See [decisions](research.md), [data](data-model.md) and
[how to verify](quickstart.md).

Rationale: A trial of the check on all pages found one flaw: at 320 px the session warning completely covers a focused link. The confirmation message at the bottom already moves covered controls into view, so the warning uses the same code. Everything else that the trial measured passes; it didn't open the shared menus, which the check does. Dragging has no alternative on the canvas, so the answers Q1 and Q2 add one with the existing buttons and positions.

Checks: The new check fails without the correction of the warning, and the Agent Studio test fails without the buttons. The extended theme checks pass at once, so each is proven by a flaw put in on purpose. The changed test files and `ci.py check` pass locally. Project checks run the complete suite in CI. See [quickstart](quickstart.md).

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`, with small browser scripts in the
components; pytest and Playwright. No new dependency, tool, state, setting, route,
stored field, permission or log event.

## Design

Flow: A person selects a community or an agent and presses a **Move** button; the card moves by 24 px, one distance of the grid, and a short text says so. At the edge of its community an agent stays, and the text says that. Choosing an item in the outline selects it as today and also brings it into view.

Layout: One row, "Move" and four small icon buttons (left, up, down, right), below the name and labels and above the tabs. Default communities have no tabs; there the row follows the label. Nothing else moves.

Reading order: Name, switch, labels, Move, tabs. The buttons are named "Move left", "Move up", "Move down" and "Move right".

Accessible use: The buttons are at least 24 px in both densities, work with a click, a tap and the keyboard, and keep the focus. The result is a polite status that is read again on every press. The zoom never changes.

Paths are below `code/management/`.

1. **Check of all pages (FR-001, FR-002, FR-004)**, new `tests/browser/test_wcag.py`, one
   test per theme, in compact density because it has the smallest controls. It loads each
   page once at 1440 px, measures, changes the width to 320 px and measures again. On
   Overview it also opens the account menu, the sidebar menu (320 px), the search and
   the notifications. Overview starts with a session that ends soon: the test measures it with
   the warning at both widths, presses **Stay signed in** and measures it without the warning.
   On the canvas it sets 100 percent first.
   - *Focus*: Tab through the page. A control fails if no sampled point of it is on top.
   - *Size*: at least 24 × 24 px, or a circle of 24 px around the center that meets no
     other control and no circle of another small one, or a link inside a text.
   - *Reuse*: `console` and `CONTENT` of `test_preferences.py`, and the part of `PROBLEMS`
     that finds the shown controls becomes a constant for both checks. Overlaps and cut off
     content stay with the existing test.
   - *Exceptions*, with their reasons, only in this file: the connection points of the canvas,
     and the zoom of 100 percent for its items.
2. **Covered focus (FR-005)**, `management_app/components/`: `allegroProtectFocus` of
   `control_toast.py` takes the covering box as a parameter, and `session_warning.py` calls
   it while the warning is shown. It ignores a control inside the warning itself.
3. **First background (FR-006)**, `tests/browser/test_theme.py`:
   `test_the_first_paint_is_already_in_the_stored_theme` also covers "no stored choice" and
   compares the first painted background, with the existing `PAINT_LOG` and `painted`.
4. **Main button (FR-007)**, same file: `test_primary_actions_use_the_button_gradient_with_white_text`
   measures the real **Stay signed in** button of a short session instead of a made-up one.
5. **Theme button (FR-008)**: `test_the_button_switches_at_once_and_keeps_focus` already proves
   the new name and the focus for click, Enter and Space. Nothing is added.
6. **Move (FR-003)**, `management_app/`: a small component in `components/studio.py`, placed by
   `pages/studio_inspector/__init__.py` for agents, custom and default communities. It sends
   the item and the direction to the canvas as a browser event. The canvas moves the card through
   the function that also saves a drag, and keeps an agent inside the full size of its community.
   A moved card that shows nothing of itself is brought into view.
7. **Outline (FR-003)**: the buttons in `pages/community_agent.py` carry the ID of their item. The
   canvas of Agent Studio listens for them and uses the placing of `studioUncover`, also for the same
   item again. The item is in view after the inspector has opened, which can make the canvas narrower. An agent in a collapsed community shows its community. The legacy page doesn't listen.
8. **Kept places (FR-003)**, `components/configuration_graph.py`: today a dragged card jumps back when the
   next item is selected, until the page is loaded again. `useCallerGraphView` reads the saved places
   again after each move, which corrects dragging and the buttons, also on the legacy canvas.
9. **Names (FR-009, FR-010)**: `docs/management-frontend.md` (table of graph conventions, the
   sentence about contrast, the canvas and the session warning), `docs/testing.md` (the new test
   file), `management_app/theme.py` and `tests/unit/test_theme.py` name WCAG 2.2 AA.

## Constitution Check

Before and after design: no violation. No check of roles or ownership changes (I, II, IV, V),
and nothing new is logged (VII). Tests come first; checks of existing behavior are proven with a
flaw put in on purpose (IX). The documentation changes with the code (III), and existing code is
shared instead of added (XVI). The change serves WCAG 2.2 AA (XVII). Other features' directories
and shared assets stay unedited (XIII). A person approves before code (XI).
