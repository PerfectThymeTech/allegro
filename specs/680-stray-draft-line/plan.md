# Implementation Plan: The state of the draft no longer shows above the page title

**Branch**: `copilot/fix-stray-draft-line-issue` | **Date**: 2026-12-31 | **Spec**: [#680](spec.md)

## Summary

Both texts get the class that the rest of the console uses for text meant for screen
readers, `allegro-sr-only`. The old console's Dashboard and Test pages don't load the
style of that class yet, so they get this one rule.

This design was tried in the browser and discarded:

| Text | Without the repair | With the repair |
| --- | --- | --- |
| State of the draft, on Channels | 139.6 × 17 pixels; the title is pushed down | 1 × 1 pixel; the title is 36 pixels below the header, as without a draft |
| "Loading", on five pages of the old and three of the new console | 57 × 24 pixels | 1 × 1 pixel |

The trial covered the light and the dark theme, in windows 1440, 950 and 320 pixels wide
for the draft and 1440 and 320 for "Loading". Each text was offered to a screen reader
once, as a status.

Rationale: The class of the two texts has no style, so the cause is the wrong name. The console already has one tested way of hiding text, and using it adds no second one.

Checks: One browser test for each text fails before the repair because the text takes visible space and passes after it, the other tests of both files and the unit tests of the controls pass, and `ci.py check`, the docs check and Project checks pass.

Evidence: {"track":"lightweight","reason":"Internal repair of one documented requirement","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`; pytest with Playwright and Chromium. No new
dependency, setting, text, event or stored value.

## Design

- **The two texts** (`draft_status` in `components/draft_review.py`, `_loading` in
  `components/frame.py`): `rx-sr-only` becomes `allegro-sr-only` (FR-001, FR-002,
  FR-004). These are its only two uses, so none is left (FR-005). Their status roles and
  the name "Loading" stay (FR-003).
- **The style** (`components/control_styles.py`): the existing rule moves, unchanged,
  into its own constant `SR_ONLY_CSS`, and `CONTROL_CSS` includes it. So the rule is
  still written once.
- **Old console** (`frame()` in `components/frame.py`): pages that don't load the
  shared styles, Dashboard and Test, load `SR_ONLY_CSS` instead of nothing. The shared
  styles themselves stay off there, so no control changes its look.
- **Tests**:

  | Text | Test |
  | --- | --- |
  | State of the draft | a new test in `tests/browser/test_drafts.py`: size of the text, distance from the header to the title before and after a draft, exactly one status |
  | "Loading" | a new test in `tests/browser/test_frame.py`, for the old and the new console: the session answer is held, then size of the text and exactly one status named "Loading" |

| Alternative | Why not |
| --- | --- |
| Only change the class | "Loading" stays visible on Dashboard and Test of the released old console |
| Give `rx-sr-only` a style | A second way of hiding text, against FR-004 |
| Load all shared styles on every old page | More than needed, and could change how those pages look |
| Remove the two texts | A screen reader would lose them |
| A new automatic check for undefined classes | Not wanted (Q1: A, not C) |

## Constitution Check

Checked before and after the design; no violations.

- **II**: nothing new is stored, sent or logged.
- **III**: `docs/management-frontend.md` and `docs/testing.md` change with the repair.
- **V**: the change stays in the Reflex application.
- **IX**: the tests are committed and seen to fail before the repair.
- **X, XI, XIII, XIV**: approval comes before any committed test or code. The change
  stays in this feature. Separate agents review it, and a person merges it.
- **XVI**: the existing class and rule are reused; no second way is added.
- **XVII**: both texts stay available to a screen reader, checked by role in both
  themes and in wide and narrow windows. No control, key or focus changes.
- Not affected: I, IV, VI, VII, VIII, XV, XVIII.

## Project Structure

```text
code/management/management_app/components/draft_review.py    # state of the draft
code/management/management_app/components/frame.py           # "Loading", styles of old pages
code/management/management_app/components/control_styles.py  # the shared rule
code/management/tests/browser/test_drafts.py
code/management/tests/browser/test_frame.py
docs/management-frontend.md, docs/testing.md
```

## Rollback

Revert the repair commit. No data or configuration needs to be restored; the two texts
then show again.
