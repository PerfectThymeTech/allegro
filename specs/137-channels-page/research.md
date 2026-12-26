# Research: Console v2 Channels page

## Where the page keeps its state

- **Decision**: Extend `SettingsState` with a few additive values.
- **Rationale**: Both pages share one draft and one publishing path, so the rules cannot drift apart.
- **Alternatives**: A second state class would copy or wrap publishing. Rejected as more code for no benefit.

## How voices are chosen

- **Decision**: Native radio inputs inside the cards, filtered on display only.
- **Rationale**: The browser supplies arrow keys, grouping and the checked state. The filter never touches the selection.
- **Alternatives**: Buttons with a pressed state need custom keyboard handling to mean "one of many".

## How "differs from live" is decided

- **Decision**: Compare the draft with the loaded revision, using the service defaults for values the revision does not store.
- **Rationale**: These are the values publishing already compares and writes.
- **Alternatives**: Tracking touched fields would keep a mark after an editor changes a value back.

## How local typing meets server values

- **Decision**: Use the shared controls with one reset number that rises on load, restore and publish.
- **Rationale**: The controls ignore ordinary echoes and take a new value only when the reset number rises.
- **Alternatives**: Separate counters for every field add state without changing the result.
