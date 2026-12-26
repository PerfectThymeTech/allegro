# Implementation Plan: Agent Studio canvas and inspector

**Branch**: `marvinbuss-136-agent-studio-canvas` | **Date**: 2026-12-25 | [Spec #136](spec.md)

## Summary

Add a second Studio layout that only the v2 registry selects. It reuses the
editor state, events, forms, position storage and page guard. The work is a new
canvas component, a page layout around the existing panels, and a few derived
fields for the cards and edges. See [decisions](research.md) and
[derived view data](data-model.md).

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","current scope"]}

Rationale: a separate v2 component keeps the legacy canvas unchanged while the
collapse, position and hidden-edge logic moves into one shared hook, so the two
canvases can't drift. Restyling the legacy component with flags was rejected
because every change would risk the console that is in use.

Checks: unit tests for the derived data and page selection, browser tests for
selecting, editing, publishing, the drawer and one keyboard journey in both
themes, the existing contrast tests, and the unchanged legacy browser suite.
Commands are in the [quickstart](quickstart.md).

## Technical Context

Python 3.15 and Reflex 0.11 management app with the xyflow version it already
pins. No new dependency, API, storage or setting. The shared theme tokens and
icons cover the design. Tests use pytest and the existing browser host with a
v2 registry.

## Constitution Check

Compact (X): a reversible interface change inside existing trust, access and
data boundaries. Before and after design: no exception. Human intent approval
comes before code (XI); tests accompany each behavior (IX); WCAG 2.2 AA in both
themes (XVII); documentation changes in the same pull request (III); no names or
prompts in logs. Stop for renewed review if scope or risk increases.

## Interaction design

Flow: open Studio → pick a card, group header or outline item → edit in the
inspector → publish from the studio bar → close the inspector or pick the next
item. Without a selection the inspector offers "Add a community" and Tools.

Layout: a studio bar with the title, status, Outline, "Add and tools" (narrow
only), Discard and Publish actions; below it the messages, then the canvas with
the legend at its top right and the inspector as a fixed-width column at the
right. The outline panel opens at the left of the canvas. The page has the
height of the window below the top bar; only the inspector and outline scroll.
Below 960 px the inspector is a drawer over the canvas.

Reading order: studio bar, messages, outline (when open), canvas, legend,
inspector. The order is the same at every width.

Accessible use: every card and group header is a focusable canvas item with its
state and selection in its name; Enter or Space selects it. The outline gives
the same choices as a plain list. The drawer takes focus when it opens and
returns it to the opener on Esc or Close. States use text, icons and line
styles as well as colour, and reduced motion and forced colours keep working.

## Project Structure

1. `code/management/management_app/services/graph_view.py` and
   `state/configuration_editor.py`: derived card and edge fields.
2. `code/management/management_app/components/`: shared canvas hook in
   `configuration_graph.py`; new `studio.py` with the v2 canvas and inspector.
3. `code/management/management_app/pages/`: new `studio.py`; small splits in
   `community_agent.py` so both pages share the same panels and actions.
4. `page_registry.py` and `management_app.py`: v2 branch and full-height flag.
5. `code/management/tests/` and `docs/`: tests and the page description.
