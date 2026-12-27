# Implementation Plan: Agent Studio lenses, zoom and minimap

**Branch**: `copilot/feature-console-v2-agent-studio` | **Date**: 2026-12-26 | [Spec #162](spec.md)

## Summary

One new v2-only module holds the view control, the canvas toolbar, the minimap,
the keys and the remembered view. The Studio canvas and the studio bar only
place them. Everything runs in the browser on what the cards already know and
what the pinned xyflow offers. See [decisions](research.md) and
[browser data](data-model.md).

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","current scope"]}

Rationale: the chosen view and the open outline are browser-side values of the
page, so a change needs no server round trip and can't reach a draft or a log.
Server state was rejected for that reason. Fading by style on the canvas instead
of changing every card keeps 200 agents fast and the measured card sizes intact.

Checks: tests in Node for zoom steps, limits, keys and stored values; browser
tests for fading, text fields, restoring per user, size changes and a small
canvas; one keyboard journey in both themes; the unchanged browser suite of
today's page. Commands are in the [quickstart](quickstart.md).

## Technical Context

- Python and Reflex management app, `@xyflow/react` 12.12.0 and Radix, all at
  the versions already pinned. No new dependency, endpoint, setting, permission
  or server state; the outline's current server state goes away.
- Storage: `localStorage`, as for the card positions.
- Lint and types: Ruff and mypy. Tests: pytest, Node for the canvas script, and
  Playwright with the existing browser host and the v2 registry.
- Performance: every step shows within 200 ms with 50 communities and 200 agents
  (SC-002).
- #354 and #360 change the same page, and #354 merges first. Merge `main` before
  the first code change and again before the last push.

## Constitution Check

Before design: a reversible interface change inside the existing trust, access
and data boundaries. The standard track applies (X). No exception is needed.

After design, unchanged:

- **Security (II)**: the page keeps its server-side editor check. Stored values
  are checked before use and never leave the browser.
- **Documentation (III)**: both guides change with the behavior. No diagram
  (clarified).
- **Python and Reflex (V)**: the module is Python with the canvas script inside,
  like the existing canvas.
- **Logging (VII)**: nothing new is logged.
- **Tests (IX)**: first in each task, for normal, boundary and damaged values.
- **Simplicity (XVI)**: one module and one browser record, both traced to the
  spec. No shared control or helper changes.
- **Accessibility (XVII)**: see *Accessible use*.
- **Human decisions (XI)**: approval comes before code. Stop for renewed review
  if scope or risk grows.

## Interaction design

Flow: open the page → the last view, zoom and position appear, or on a first
visit Structure with everything fitted → switch to Voice or Text → agents
without that addition fade → move with the toolbar, the keys, the pointer or the
minimap → leave and return to the same view. Until the editor zooms or moves,
the canvas fits again whenever its size changes; afterwards it stays put.

Layout: the view control sits right of the title in the studio bar. In the
canvas the toolbar is at the bottom left (outline, zoom out, level, zoom in,
fit), the minimap at the bottom right and the legend at the top right, as in the
images. The legend scrolls before it reaches the toolbar or the minimap. The
minimap shows only when it fits beside the toolbar and below a usable legend.
Fit to screen leaves room for the legend and the toolbar. A faded card has no
fill or shadow, a thin border and muted, regular-weight text; its name keeps
4.5:1 contrast. Selected cards keep their ring.

Reading order: studio bar (title, view control, then its existing items),
messages, outline when open, canvas toolbar, cards, legend, warnings bar,
inspector. The toolbar comes before the cards, so the outline is reachable
without passing 200 agents.

Accessible use: the view control is a named group of toggle buttons; Voice and
Text have tooltips on hover and focus. The toolbar is a named group of buttons
with names, tooltips and visible focus. The outline button says whether the
outline is open, and the zoom buttons refer to the level. A button at its limit
is marked disabled but keeps the focus. A change of the view by the editor is
announced once; restoring it isn't. +, -, 0 and F work only with the focus in
the canvas, not in a text field and not with Ctrl, Alt or Cmd. Esc in the
outline closes it and returns the focus to its button. The minimap is hidden
from assistive technology and takes no focus. Zoom, fit and jumps are never
animated.

## Project Structure

1. `code/management/management_app/components/studio_view.py` (new): view
   control, toolbar, minimap, keys, remembered view and their styles.
2. `code/management/management_app/components/studio.py`: the canvas uses the new
   module instead of the default zoom buttons and its own fitting; cards say
   whether they have an addition.
3. `code/management/management_app/pages/studio.py`: places the view control,
   passes the view and the outline to the canvas, and drops the Outline button
   and its server state.
4. `code/management/tests/` and `docs/`: tests and descriptions.

`configuration_graph.py`, `control_selection.py` and today's page don't change.

## Rollout and recovery

The v2 console is off by default, so nothing changes for today's users. Reverting
the pull request restores the previous canvas; a leftover browser record has no
effect.
