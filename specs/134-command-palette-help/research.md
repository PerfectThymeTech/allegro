# Research: Console v2 command palette and keyboard help

## Where searching happens

- **Decision**: Filter in the browser component. Reflex receives only "load".
- **Rationale**: Reflex sends every state value and event to the server, which FR-004 forbids for the search text.
- **Alternatives**: A Reflex text value is less code but sends each key press.

## How agents and settings are read

- **Decision**: One read of the configuration Agent Studio shows (the personal draft, if drafts are on), through the existing editor services, when the dialog opens.
- **Rationale**: The endpoint already refuses users without the editor role. A refusal returns no results and is not shown as a failure. `enter_view` keeps the version a tab has open if it has unpublished edits, or if personal drafts are off. The stored agents alone could then miss a new agent or offer one that Agent Studio can't open yet. After a successful read the source therefore asks the same check as `enter_view` which version applies (Q11).
- **Alternatives**: A new search endpoint adds an interface without need. Loading on every page view adds reads that most visits never use.

## How a page learns what to select

- **Decision**: The page's v2 load handler reads the parameter from the address. Channels already has its own; Agent Studio gets one that wraps the shared handler, so the legacy page doesn't change.
- **Rationale**: In Reflex 0.11, `useEventLoop` runs the load handler again when only the query changes, so this also works from Agent Studio to Agent Studio. The handler clears unknown selections and messages first, so the parameter must be applied last.
- **Alternatives**: Selecting through a dialog event would not work for a pasted address.

## Why the parameter is removed after use

- **Decision**: Remove it with `history.replaceState` once applied, only if the browser is still on that page.
- **Rationale**: A reconnect runs the load handler again with the live address. A parameter left there would undo a selection made since. Reflex reads the query from `window.location`, so it sees the removal.
- **Alternatives**: Remembering the last applied value would ignore a second jump to the same agent.

## Which dialog

- **Decision**: The Radix dialog already in the app, with a combobox and listbox inside.
- **Rationale**: It keeps the focus inside and handles Esc. The component returns the focus itself, because a shortcut has no opening button.
- **Alternatives**: A new command-menu package adds a dependency for about one component.

## Which shortcuts Help lists

- **Decision**: Ctrl K or ⌘ K, the dialog keys, and the Agent Studio keys on that page only.
- **Rationale**: `components/studio.py` handles Enter and Space today, and Esc only while the settings cover the canvas in a narrower window; Help says so. A tester can't use the Agent Studio keys, so they don't show elsewhere.
- **Alternatives**: The prototype's Test Lab keys don't exist.
