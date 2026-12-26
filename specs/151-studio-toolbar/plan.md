# Implementation Plan: Agent Studio toolbar and reachability

**Branch**: `copilot/add-toolbar-and-reachability` | **Date**: 2026-12-26 | [Spec #151](spec.md)

## Summary

Add two v2-only modules: the Add menu with its five dialogs, and the warnings
bar with the navigation count. Both call the actions and rules the editor
already has. The v2 Studio page places them, and the navigation link shows the
count. See [decisions](research.md) and [derived data](data-model.md).

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","current scope"]}

Rationale: thin v2 states call today's editor actions and read whether the edit
was accepted, so rules, messages and role checks stay in one place and today's
page is not touched. Changing the shared actions to return a result was rejected
because the page in use depends on them.

Checks: unit tests for which warnings appear and in which order, what each fix
changes, refused adds, unavailable entries, roles and the source of the count;
one keyboard browser journey in both themes; the unchanged browser suite of
today's page. Commands are in the [quickstart](quickstart.md).

## Technical Context

Python and Reflex management app with the versions it already pins. The menu and
dialogs use Radix components that come with Reflex; dialogs are already used in
the app. No new dependency, API, permission, setting, stored data or rule. Tests
use pytest and the existing browser host with the v2 registry.

## Constitution Check

Before design: a reversible interface change inside the existing trust, access
and data boundaries, so the compact path applies (X). No exception is needed.

After design, unchanged:

- **Security (II)**: every edit runs through the existing server-side editor
  check. The count reads the configuration through the existing editor request,
  which checks the role on the server; other users trigger no read.
- **Simplicity (XVI)**: two modules, each traced to a requirement, and no shared
  helper.
- **Tests, documentation, accessibility (IX, III, XVII)**: in the same change as
  the behavior.
- **Logging (VII)**: refused rules are recorded as today; names, prompts and
  counts are never logged.
- **Human decisions (XI)**: approval comes before code. Stop for renewed review
  if scope or risk grows.

## Interaction design

Flow: open Add → choose an entry → fill in the dialog → save → the new item is
selected and its settings show in the inspector. A refusal keeps the dialog open
with the entries and the rule's message. In the warnings bar: read a problem →
press its fix or open the community → the line disappears when the problem is
gone.

Layout: Add (plus icon and chevron) and Test agent at the right end of the
studio bar, with the existing Discard and Publish actions. The warnings bar sits
below the canvas and left of the inspector, one line per kind of problem:
warning icon, bold summary, names and explanation on the left, actions on the
right. Actions wrap below the text when the line is narrow, and a long bar
scrolls instead of hiding the canvas. The count is a badge at the end of the
Agent Studio entry.

Reading order: studio bar (Outline, Tools on narrow windows, Add, Test agent,
Discard, Publish), messages, outline when open, canvas, warnings bar, inspector.

Accessible use: the menu works with the arrow keys, Enter and Esc. Entries that
can't be used, and Test agent without the tester role, stay focusable, are
announced as unavailable and show their reason as text. A dialog has a title,
labels its fields, announces a refusal and returns focus to Add when closed.
The bar is announced politely when it changes; each action names the communities
it affects, and focus moves to the next action or the canvas when the used one
disappears. The navigation entry's accessible name includes the count, also on
the narrow icon rail, where the badge itself is hidden like the existing ones.

## Project Structure

1. `code/management/management_app/components/studio_menu.py` (new): Add menu,
   dialogs, their state, and the Test agent button.
2. `code/management/management_app/components/studio_warnings.py` (new):
   warnings, fixes, bar, and the count with its state.
3. `code/management/management_app/pages/studio.py`: places both, renames the
   narrow button to "Tools" and shows only Tools without a selection.
4. `code/management/management_app/components/frame.py`: the count on the
   Agent Studio link, v2 only.
5. `code/management/tests/` and `docs/`: tests and descriptions.

## Rollout and recovery

The v2 console is off by default, so nothing changes for today's users. Reverting
the pull request restores the previous toolbar; no data needs converting.
