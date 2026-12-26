# Feature Specification: Console v2 command palette and keyboard help

**Feature Branch**: `copilot/feature-console-v2-command-palette-help`

**Issue**: #134 · Parent #176

**Created**: 2026-12-26

**Status**: Draft

**Input**: Add **Search or jump to** (Ctrl K, or ⌘ K on a Mac) and **Help** to
the Console v2 top bar. The dialog finds pages, agents and Channels settings.

Today the sidebar is the only way to move around, and finding one agent or
setting means knowing its page.
Expected: a signed-in user opens a dialog from any v2 page, types part of a
name and lands on that page, agent or section. Help shows the shortcuts that exist.

```sdd-scope
{
  "repair": false,
  "expected": "From any v2 page a user can find and open the pages they may use, and editors can also find agents and Channels settings, by keyboard or pointer.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Every signed-in v2 user sees two new top bar controls."},
    "intentChanged": {"value": "yes", "fact": "Issue #134 asks for a search dialog and Help that no approved spec describes."},
    "interaction": {"value": "yes", "fact": "Adds a dialog, a global shortcut, a results list and a Help popover."},
    "interface": {"value": "yes", "fact": "The Agent Studio and Channels page addresses gain an agent and a section parameter."},
    "data": {"value": "no", "fact": "Reads agent names and settings that editors can already read; nothing new is stored."},
    "access": {"value": "no", "fact": "Existing roles apply unchanged and the server still decides what each user receives."},
    "security": {"value": "no", "fact": "Sign-in and its accepted return addresses stay as they are (Q4), and existing role checks decide what the server returns."},
    "privacy": {"value": "no", "fact": "The search text stays in the browser and is never sent or logged."},
    "breaking": {"value": "no", "fact": "Page addresses without parameters work as before and the legacy shell is unchanged."},
    "destructive": {"value": "no", "fact": "The feature only navigates and never changes a configuration."},
    "irreversible": {"value": "no", "fact": "Nothing is stored, so removing the controls restores the previous state."}
  }
}
```

Acceptance scenarios: US1 1-5, US2 1-4 and US3 1-2 below are new cases.

## Clarifications

### Session 2026-12-26

[Reply to C134-1](https://github.com/PerfectThymeTech/allegro/pull/360#issuecomment-8086192108), decided by Copilot under
@marvinbuss's [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
to apply recommended options. He did not answer these questions personally.

- Q1: Should the dialog and top bar follow the images? → A: yes, one flat list
  with pages first, then agents, then settings, and the type on the right. Help is
  a small popover.
- Q2: Does this change need a new diagram? → A: not required; a few sentences in
  the documentation are enough.
- Q3: Which Channels settings can an editor find? → A: the four available sections
  and each editable setting by the name the Channels page uses. A setting opens its
  section.
- Q4: Does a link keep its agent or section through sign-in? → A: no, sign-in stays
  as it is. Such links work for people who are signed in.

Visual decision: Q1 A, search field on top, then one flat list with pages, agents and settings in that order, name on the left and type on the right, then the key hints; Help is a small popover at its top bar button.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Jump to a page (Priority: P1)

A user opens the dialog, types part of a page name and opens that page.

**Why this priority**: It helps every role and works without any other data.

**Independent Test**: As a tester, open the dialog by shortcut, filter, and open
a page using only the keyboard.

1. **Given** any v2 page, **when** the user presses the shortcut or selects
   **Search or jump to**, **then** the "Jump to" dialog opens with an empty
   search field in focus and lists the pages the user may open.
2. **Given** the open dialog, **when** the user types, **then** only names that
   contain the text remain, ignoring case, and the number of results is announced.
3. **Given** results, **when** the user presses the arrow keys and Enter, **then**
   the selected result is announced as it changes and Enter opens it.
4. **Given** the open dialog, **when** the user presses Esc, **then** it closes and
   focus returns to where it was.
5. **Given** text that matches nothing, **then** a clear message says so.

### User Story 2 - Jump to an agent or setting (Priority: P1)

An editor finds an agent or a Channels setting without knowing its page.

**Why this priority**: This is the main problem in the issue.

**Independent Test**: As an editor, type "bill", open Billing Desk and check that
Agent Studio shows it selected. As a tester, check that no agent or setting arrives.

1. **Given** an editor, **when** they type "bill" and open Billing Desk, **then**
   Agent Studio opens with that agent selected.
2. **Given** an editor, **when** they open a Channels result, **then** Channels
   opens with that section selected.
3. **Given** a user without the editor role, **when** they open the dialog,
   **then** the server returns no agents or settings and only pages show.
4. **Given** agents or settings that fail to load, **then** pages still work and
   the dialog says what is missing and offers **Retry**.

### User Story 3 - Learn the shortcuts (Priority: P2)

A new user opens **Help** to see which keyboard shortcuts they can use.

**Why this priority**: The shortcut is hard to discover without it.

**Independent Test**: Open Help by keyboard and try each listed shortcut.

1. **Given** any v2 page, **when** the user opens **Help**, **then** it lists only
   shortcuts that work today.
2. **Given** open Help, **when** the user presses Esc, **then** it closes and focus
   returns to the button.

### Edge Cases

- The shortcut works while typing in a field and keeps what was typed. It does
  nothing while another dialog is open.
- An agent that no longer exists: Agent Studio opens with nothing selected and
  says the item is unavailable. An unknown section opens Voice.
- Someone who signs in from a link with an agent or section lands on the page
  without the selection, as sign-in works today.
- Unpublished edits stay when the user jumps to another page, as with the sidebar.
- A role removed while the dialog is open: the next load returns no agents or
  settings, and the pages keep their own access checks.
- Two agents with the same name both show.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The v2 top bar MUST offer **Search or jump to** with its shortcut,
  Ctrl K or ⌘ K on a Mac. Both MUST open a "Jump to" dialog with an empty query.
  The legacy shell stays unchanged.
- **FR-002**: The dialog MUST list only the pages the user may open and filter all
  results by a case-insensitive "contains" match on the name as the user types.
  Results MUST form one list with pages first, then agents, then settings, each with
  its type.
- **FR-003**: For editors the dialog MUST also find the agents that Agent Studio
  shows, the four available Channels sections and each editable Channels setting,
  under the names those pages use. Opening one MUST open its page with that agent,
  or the section that holds the setting, selected through an agent or section
  parameter in the address. Sign-in MUST stay unchanged.
- **FR-004**: The server MUST return no agents or settings to a user without the
  editor role. The search text MUST NOT be sent to a server or logged.
- **FR-005**: Arrow keys, Enter and Esc MUST work. Focus MUST stay in the dialog and
  return to where it was on closing. The number of results and the selected result
  MUST be announced.
- **FR-006**: If agents or settings fail to load, pages MUST still work and the
  dialog MUST offer **Retry**. No match MUST give a clear message.
- **FR-007**: **Help** MUST list only shortcuts that exist, and work by keyboard.
- **FR-008**: Both themes MUST meet the existing contrast rules. Below 768 px the
  search button MUST become an icon with the same accessible name.
- **FR-009**: Later pages MUST be able to add their own kinds of result without
  changing how the dialog searches, selects or opens results.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor can open a named agent from any v2 page using only the
  keyboard, in both themes.
- **SC-002**: A user without the editor role receives no agent or setting, checked
  at the server and not only on screen.
- **SC-003**: With agents and settings unavailable, every permitted page can still
  be opened from the dialog.
- **SC-004**: Every shortcut listed in Help works when tried.

## Assumptions

- The images in #134 show layout and character to match, not measurements. Their
  drafts, counts and extra pages are sample data.
- After opening a result, focus moves as it does after a sidebar link.
- The third image shows a prototype message. Sending with Enter, a new line with
  Shift Enter and talking with Space are not shortcuts in Test Lab today, so Help
  leaves them out.
- Agent Studio (#136) and Channels (#137) are merged, so both link targets exist.
- Out of scope: releases, callers, datasets, judges, quality items, search on the
  server, new permissions, stored data, and activating or deploying the v2 shell.
