# Implementation Plan: Console v2 layout and data display

**Branch**: `copilot/fix-98260977-1430241032-37f84bd1-67e5-44fc-8e7d-a9a5b0a1602b` | **Date**: 2026-12-14 | **Spec**: [#124](spec.md)

**Input**: Issue #124 and three clarification rounds on PR #188.

## Summary

Build reusable Reflex views. Pages supply bounded data, content slots and
event handlers. The fixture host demonstrates the views and three sample
compositions. Only the shared data-area wrapper and Status timestamps change
on existing pages. Leave the shell, charts, preferences, control implementations
and other page layouts with their owning issues.

## Technical Context

- Management web app: Python 3.15, Reflex 0.11.0, existing uv locks.
  Use Python component factories, semantic elements and `theme.var()`.
  Limit client hooks to browser behaviour, via Reflex as in `frame.py`.
- No new package, storage, endpoint or service. Only owners fetch and page
  data. Render only supplied cells/events; one Tab stop per nonempty selectable
  grid and no request for arrow keys.
- Both #117 themes, 52 symbols, six user stories. One local 1,000 ms
  threshold per loading area; no polling. No gallery data in product builds.
- Existing pytest, Chromium/Playwright, Ruff and strict mypy. See the
  [validation guide](quickstart.md) for commands and expected results.

## Constitution Check

Before research: the scope fits the existing management app and its trust
boundary. After design: no exception requested. These are implementation
and release checks, not evidence that the feature is already implemented.

| Principles | Design and verification |
| --- | --- |
| I, IV, VI–VIII, XVIII | Existing Azure hosting and management `GET /v1/status` only. No new quota, Terraform resource, runtime call path, service contract, model behaviour, telemetry or availability target. Same session, role checks and recovery. |
| II, XV | Keep protected data with authorized owners. Render untrusted values as text, never executable strings. Only static reviewed icons, safe error copy, synthetic fixtures and allowlisted Status fields. Test hostile values and route isolation; retain CI scans. |
| III, XVI | Diagrams below, [research](research.md) and [UI contract](contracts/display.md). Update `docs/management-frontend.md` and `docs/testing.md` with implementation. Roll back by redeploying the previous UI; no migration. |
| V, IX, XII, XVII | Locked Reflex app. Write tests before or with each change. Meet **WCAG 2.2 AA** in addition to FR-031's 2.1 criteria: include focus not obscured and target size/spacing alongside semantics, contrast, keyboard and assistive technology checks. Run full CI, not just quick tests. |
| X, XI, XIII, XIV | #124 only; resolve analysis findings with a human, require explicit implementation approval, convergence, independent reviews and maintainer merge. |

## Boundaries and interaction

```mermaid
flowchart LR
  API["Existing status API"] --> State["StatusState: allowlisted fields"]
  State --> Status["Status page"]
  Owners["Page owners"] --> Wrapper["page_content"]
  Wrapper --> States["Delayed loading and error views"]
  States -->|Retry| Owners
  Status --> Wrapper
  Status --> Time["Browser time formatter"]
  subgraph Fixture["Test host only"]
    Samples["Synthetic examples"] --> Gallery["Gallery section"]
  end
  Gallery --> Wrapper
  Gallery --> Time
  Gallery --> Display["Layout, rows, icons, tables, meters and events"]
  Tokens["Theme tokens"] --> Display
  Tokens --> States
```

```mermaid
sequenceDiagram
  actor User
  participant Grid as Selectable grid
  participant Owner as Page or fixture
  Owner->>Grid: Rows and selected key
  User->>Grid: Tab then navigation keys
  Grid->>Grid: Move focus only
  User->>Grid: Enter, Space or click
  Grid->>Owner: Choose row key once
  Owner->>Grid: Reflect selection or clear missing key
  Grid-->>User: Visible and announced state
```

## Delivery decisions

1. Start with the fixture boundary and common tokens. Scope styles to
   the component family. Share icon, meter and time primitives rather than
   duplicating them in each composition. Use the [original SVG symbols](research.md#design-symbols-and-contrast)
   for FR-013 and verify the gallery against the same reference.
2. Keep native tables rather than grids for read-only content, and native
   buttons rather than clickable list items. Keep focus and time conversion
   in the browser rather than requiring server events for either.
3. Use slots rather than importing #123 controls into the low-level icon
   and layout modules: controls also need icons. Keep the first gallery
   registration when integrating parallel work. Do not add runtime feature
   detection, duplicate libraries or a production gallery switch.
4. Recheck `main` before merge. If #189 is present, #188 must replace both
   galleries' stand-ins, switch Retry and test both sections. Otherwise
   verify the temporary paths and communicate the same checklist to #189;
   the second merger proves SC-009. Neither PR blocks the other.

## Project Structure

### Documentation (this feature)

[Research](research.md) records decisions and rejected alternatives.
[Data model](data-model.md) describes ownership and transitions;
[contract](contracts/display.md) defines the UI boundary. The quickstart
drives verification. `tasks.md` orders the work; `gates.md` records decisions.

### Source Code (repository root)
```text
code/management/
  management_app/
    components/
      icons.py       # static symbols, sizes, tiles and fallback
      display.py     # layout, KPI, lists, facts, tiles, meter and events
      table.py       # semantic tables and selectable grid
      states.py      # loading, error, empty and notice views
      time_display.py
      frame.py       # existing page_content and delay
    theme.py
    state/status.py
    pages/status.py
  tests/
    editor_app.py
    gallery.py
    gallery_display.py
    unit/
    browser/
```
