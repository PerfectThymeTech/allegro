# Implementation Plan: Console v2 command palette and keyboard help

**Branch**: `copilot/feature-console-v2-command-palette-help` | **Date**: 2026-12-26 | **Spec**: [#134](spec.md)

## Summary

Add one component module and one state module for the dialog, fill the empty
search and Help slots of the v2 top bar, and let Agent Studio and Channels read
an agent or section from their address. Searching happens in the browser. See
[decisions](research.md), [state](data-model.md), the
[address contract](contracts/addresses.md) and [checks](quickstart.md).

Rationale: Standard track. Users get a new way to move around and two page addresses gain a parameter, but roles, sign-in and stored data stay the same. Agents and settings come from the configuration read that Agent Studio already uses, so the server's existing editor check decides who receives them.

Evidence: {"track": "standard", "reason": "intentChanged, interaction, interface", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "tasks", "current scope"]}

## Technical Context

Existing Python 3.15 and Reflex 0.11 management app. No new dependency, endpoint,
store, permission or environment setting. The dialog uses the Radix dialog that
the app already ships. Tests use pytest and the Playwright browser host; lint and
types run through `ci.py check`. Only the v2 shell changes.

Three open pull requests touch the same files: #351 (`components/frame.py`,
`pages/studio.py`), #354 (`pages/studio.py`) and #361 (Channels, and Status leaves
the v2 navigation). Merge `main` before the first code change and before the last
push. Pages come from the registry, so a removed page also leaves the dialog.

## Constitution Check

Before and after design: pass, no exception. The existing editor check on the
server decides what is returned (II). Docs change with the code (III). Tests come
first in each task (IX). No answer so far approves implementation (XI). The list
of sources is a plain tuple, not a registration framework (XVI). WCAG 2.2 AA is
checked by keyboard, name, state, announcement and contrast in both themes (XVII).
No prompt, tool or routing value changes (XVIII).

## Design

- **Pages** come from the page registry, limited by the session's own page list in
  the browser. They need no server call, so they work when the rest fails.
- **Agents and settings** load each time the dialog opens. The state module holds a
  plain tuple of sources. A source has a name, the page whose access it needs, a
  read and a function that turns the response into results. The browser asks for
  results only if its session may open the page of at least one source; the server
  still checks every read. This feature adds one source, for Agent Studio, that
  serves agents and settings from one read. Once the read has succeeded, the
  agents are those Agent Studio shows in this tab: the version it has open if it
  would keep that one, otherwise the version just read. The check in `enter_view`
  that decides this moves into one method, which both use. Nothing refreshes Agent
  Studio or points out a newer version.
- **Search text** lives only in the browser component. It is never a Reflex state
  value or event argument.
- **Setting names** move from literals in `pages/channels.py` to two maps beside
  `SECTION_FIELDS`. The page and the dialog both use them.
- **Links** use the app's router, so unpublished edits survive. Each page applies
  its parameter after loading and then removes it from the address. Otherwise a
  reconnect, which loads the page again, would undo a later selection.
- **Shortcut** works while typing. It does nothing while another dialog is open,
  including the session warning. Help is a popover, not a dialog: the shortcut
  closes it and opens the search.
  Esc in the dialog doesn't reach the Agent Studio settings behind it.

## Interaction design

Flow: Press Ctrl K (⌘ K on a Mac) or select **Search or jump to**. Pages show at once; agents and settings follow. Type to filter, move with the arrow keys and press Enter, or select a result. The dialog closes, the page opens and its content takes the focus, as after a link in the narrow menu. Esc closes and returns the focus. If agents and settings fail to load, a message and **Retry** appear below the pages. No match says "No results for" with the typed text.

Layout: The search button leads the right side of the top bar, with its shortcut; Help follows the theme switch. The dialog sits near the top, centred: search field, one scrolling list with the name on the left and the type (Page, Agent, Section or Setting) on the right, then the key hints. Help is a small popover below its button. Below 768 px the search button is an icon and the dialog uses the available width.

Reading order: Dialog title, search field, results (pages, agents, settings), load message with **Retry**, key hints. The document order is the same at every width.

Accessible use: The search field is a combobox that keeps the focus and names the active option in a listbox. A polite status announces the number of results and the load failure. Tab reaches **Retry** and stays in the dialog. The icon button keeps the name "Search or jump to". Help opens with Enter or Space and returns the focus on Esc. The selected result has a marker as well as a colour.

Help lists the shortcut, the dialog keys and, on Agent Studio only, Enter or Space to open settings and Esc to close them when they cover the canvas (narrower windows). These exist today.

Checks: Unit tests for the state, the server's role check and the two address parameters; one browser file with the keyboard journey in both themes, the failure case and proof that the search text stays in the browser. See [quickstart](quickstart.md).

## Project Structure

- `code/management/management_app/components/command_palette.py` (new): the search
  button, dialog, shortcut and Help.
- `code/management/management_app/state/command_palette.py` (new): sources and load.
- `code/management/management_app/components/frame.py`: fills the two slots.
- `code/management/management_app/state/configuration_editor.py`: a load handler
  for the v2 Agent Studio that wraps `enter_view` and then reads `agent`;
  `page_registry.py` binds it. The legacy page keeps `enter_view`, whose check for
  keeping or reloading the open version becomes a method the dialog also uses.
- `code/management/management_app/state/settings.py`: `enter_channels` reads
  `section`; the name maps that `pages/channels.py` uses.
- `code/management/tests/unit/test_command_palette.py`,
  `tests/unit/test_studio_address.py` and `tests/browser/test_command_palette.py`
  (new), plus `tests/unit/test_settings_state.py`.
- `docs/management-frontend.md` and `docs/testing.md`.
