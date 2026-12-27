# Research: Focused buttons and cards stay clear of the Studio minimap

## Causes

- The canvas moved only for a focused card, not for a button on it, and only
  when one part covered all of it.
- **Fit to screen** used fixed margins. They left room for the toolbar and the
  legend, but none for the minimap.
- The removal looked for the first row with the ID. A colleague and a connection
  can have the same ID, so the first of the two went.

## Decision

Measure the covering parts on the page and use the result for both the focus and
the fit. Find a row by its kind and ID, as the list's own key already does.

## Alternatives rejected

| Alternative | Why not |
| --- | --- |
| React Flow's own panning on focus | Handles cards only, and centers the wrong place for agents inside a community |
| Larger fixed margins | Waste space where the minimap is hidden, and are wrong as soon as a part changes its size |
| Hide the minimap while the keyboard is used | Takes away a part that the editor chose to see |
| Refuse the same ID for a colleague and a connection | Changes the rules for configurations and doesn't help existing ones |
