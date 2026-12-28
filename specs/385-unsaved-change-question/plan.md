# Implementation Plan: Editor pages ask before a change made a moment ago is lost

**Branch**: `copilot/fix-losing-unsaved-changes` | **Date**: 2026-12-28 | **Spec**: [#385](spec.md)

## Summary

The pages ask only when the server's `dirty` value says that something is
unsaved. Between the first key and the server's answer, nobody knows about the
change. The fix adds one mark in the browser for that time. The existing
questions look at it beside `dirty`.

A trial of this design worked on all four pages, so no page is left out. It
changed about 65 lines in 10 files and was discarded. After `main` changed the
leave question for the callers (#474), the trial was repeated on Judges and
today's page.

Rationale: Only the browser knows about a change that the server hasn't answered, so the mark belongs there; every field already receives the server's value, so comparing with it shows the answer without a new message.

Checks: The regression test fails on both pages before the fix and passes after it, the existing browser tests of the four pages and the unit tests of the leave question pass unchanged, and `ci.py check` and Project checks pass.

Evidence: {"track":"lightweight","reason":"Internal repair of one documented requirement","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`, with browser code in JavaScript
strings on React; pytest with Playwright. No new dependency, setting, text,
server event or stored value.

## Design

- **The mark** (`components/controls.py`): a small helper keeps, for the page,
  one check per field that says whether the field still waits for the server.
  `allegroMarkUnanswered` adds a check and returns how to remove it;
  `allegroHasUnanswered` says whether any field waits. It keeps no text.
- **Shared text control** (`useAllegroDraft`): marks its field while the local
  text differs from the server's value. The mark goes away when both are equal
  again or the control disappears (FR-001, FR-003). This also covers the slider
  and the stepper, which use the same function.
- **Plain fields**: one `input` listener in the leave guard marks a field that
  carries the server's value in a `data-server-text` attribute. The field waits
  while its text differs from that value and it is still on the page. So a field
  that sends after 0.2 or 0.5 seconds counts from the first key, and the answer
  is recognized by its value. The fallback named in the answers, the next state
  of the page, isn't needed. The attribute is set in the four places that build
  these fields: `field_control`, Studio's `_text_field`, and `_trait` and
  `_criterion` of the callers.
- **The questions**: closing, reloading and links that load the console anew
  use the browser's question, through a second check in
  `CallerConfigurationLeaveGuard`, which only the four pages have. Judges and
  Simulated callers also ask on links inside the console, through
  `LeaveQuestion`. Agent Studio and today's page don't (FR-002). All texts stay
  (FR-004). `LeaveQuestion` also has a `pending` value since #474: a caller made
  from a test session that hasn't opened yet is cleared without a question. That
  stays; the mark counts like `dirty` there, not like `pending`.
- **Fields that don't count today**: the name in **New judge** and the number of
  conversations per caller use the shared control but aren't unsaved changes.
  They switch the mark off with `guarded=False` (FR-005). Fields without the
  attribute, such as searches, never ask.
- **Known behavior that stays**: when the browser asks before a reload, Reflex
  closes its connection even if the user stays, and opens it with the next
  change. Until then the page keeps asking, because the last change may not be
  saved.
- **Regression test**: one test with today's configuration page and Judges as
  rows. The test holds back the server's messages, types, reloads and follows a
  link. Then it lets the messages through, types on, saves, and reloads without
  a question. It waits for events and states, never for a time.

| Alternative | Why not |
| --- | --- |
| Mark only the shared text control | Agent Studio and today's page would still lose text (Q1) |
| Change every plain field component | Many places for the same rule; one listener does it |
| Clear the mark with the next state of the page | Any other update could clear it too early; the value is exact |
| Let the server confirm each change | A server change without need |
| Always ask | Would ask without a change |

## Constitution Check

Checked before and after the design; no violations.

- **II**: the browser compares values that it already shows. Nothing is stored,
  sent or logged.
- **III**: `docs/management-frontend.md`, `docs/configuration-guide.md` and
  `docs/testing.md` change together with the fix.
- **V**: the change stays in the Reflex application.
- **IX**: the regression test is committed and seen to fail before the fix. No
  existing test changes.
- **X, XI, XIII, XIV**: approval comes before any test or code. The change stays
  in this feature. Separate agents review it, and a person merges it.
- **XVI**: one helper and one listener, with no second way for any page.
- **XVII**: focus, keys, names and look stay the same; the questions are the
  existing ones.
- Not affected: I, IV, VI, VII, VIII, XV, XVIII.

## Project Structure

```text
code/management/management_app/components/
  controls.py               # the mark; useAllegroDraft sets it
  control_fields.py         # guarded switch, import
  control_selection.py      # guarded switch, import
  configuration_graph.py    # listener and check in the leave guard
  evaluation_page.py        # LeaveQuestion looks at the mark
  caller_editor.py          # server's value on _trait and _criterion
  caller_runs.py            # number of conversations: guarded=False
code/management/management_app/pages/
  agents.py                 # server's value in field_control
  judges.py                 # New judge name: guarded=False
  studio_inspector/instructions.py  # server's value in _text_field
code/management/tests/browser/test_judges.py   # regression, at the end
docs/management-frontend.md, docs/configuration-guide.md, docs/testing.md
```

## Rollback

Revert the fix commit. No data or configuration needs to be restored; a change
made a moment ago can then be lost without a question again.
