# Implementation Plan: Agent Studio Handovers tab

**Branch**: `copilot/feature-console-v2-handovers-tab` | **Date**: 2026-12-26 | [Spec #164](spec.md)

## Summary

One pure function derives the rows of an agent from the draft. The Handovers tab
and the header count both use it. The tab's own state runs today's editor
actions and remembers what was removed. A shared set of example graphs compares
the rows with the call runtime. See [decisions](research.md) and
[derived data](data-model.md).

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","current scope"]}

Rationale: the tab calls the editor actions that exist, so rules, messages, role
checks and telemetry stay in one place and today's page is not touched. The two
applications deploy separately and can't import each other, so shared examples,
not shared code, keep the rows and the runtime equal.

Checks: unit tests for the rows, both comparisons, refusals, the limit, roles and
restoring; one keyboard browser journey; the unchanged browser suite of today's
page. Commands are in the [quickstart](quickstart.md).

## Technical Context

Python and the Reflex management app with the versions already pinned. The list
of targets uses the Radix popover that comes with Reflex, and the dialogs use the
alert dialog the app already has. No new dependency, endpoint, permission,
setting, stored data or rule. Tests use pytest and the existing browser host.

## Constitution Check

Before design: a reversible interface change inside the existing trust, access
and data boundaries, so no Enhanced risk applies (X). No exception is needed.

After design, unchanged:

- **Security (II)**: every read and edit runs through the existing server-side
  editor check. Removed handovers are kept in server-side session state and never
  sent to the browser.
- **Simplicity (XVI)**: one function, one tab module and one set of examples, each
  traced to a requirement.
- **Tests, documentation, accessibility (IX, III, XVII)**: in the same change as
  the behavior.
- **Logging (VII)**: refusals are recorded as today, with the rule name only.
- **Human decisions (XI)**: approval comes before code. Stop for renewed review if
  scope or risk grows.

## Interaction design

Flow: read the rows → **Add a handover target** → type in the filter → choose a
target → the list closes and the focus is on the new row. Remove a colleague →
the row disappears and the focus moves on. Remove a connected or routed community
→ a dialog says what is lost → confirm, or cancel and return to the button. A
refusal shows its message above the add control and changes nothing.

Layout: one flat list as in the image. A row has an icon, the target's name, its
reason below, and at the right either a remove button or the text "Locked". A
connected or routed community also names its entry agent, and the Routing row
names the communities it can reach. A row that isn't offered stays in its place
and says why. The add control sits below the list; its panel holds the filter and
the groups **Same community** and **Other communities**, or one group for Routing.

Reading order: notice that nothing is offered, colleagues, connected communities,
Routing, Goodbye, refusal message, Add a handover target.

Accessible use: rows are a list, and each remove button names its target. The
filter and both groups are labelled, and every target is a button reached with
Tab. Esc closes the panel and returns to the add control without closing the
drawer. At the limit the add control stays focusable, is announced as unavailable
and shows the reason. Refusals and changed rows are announced politely. States are
text, never only color or an icon.

## Project Structure

1. `code/management/management_app/services/handover_rows.py` (new): the rows.
2. `code/management/management_app/pages/studio_inspector/handovers.py`: replaces
   today's function with the tab and its state.
3. `code/management/management_app/state/inspector.py`: the count uses the rows.
4. `code/contracts/handover_vectors.py` (new) and one entry in
   `code/contracts/README.md`: example graphs with the expected handovers.
5. `code/backend/tests/unit/test_handover_rules.py` and `code/management/tests/`:
   tests. `docs/`: the two guides.

`pages/studio.py`, the canvas (#397) and the other tabs (#406, #407) are not
touched. `main` is merged before the first code change and before the last push.

## Rollout and recovery

The v2 console is off by default, so nothing changes for today's users. Reverting
the pull request restores the previous tab; no data needs converting.
