# Implementation Plan: Console v2 · Shared UI components: actions and form controls

**Branch**: `copilot/fix-98260977-1430241032-70f86293-9f84-4e1a-851d-37afa17affd7` | **Date**: 2026-12-14 | **Spec**: [#123](spec.md)

**Input**: [Issue #123](https://github.com/PerfectThymeTech/allegro/issues/123)
and both rounds of [clarifications](spec.md#clarifications). Design only;
implementation requires a separate human decision on #189.

## Summary

Build reusable Python/Reflex controls and one scoped, token-based stylesheet.
Exercise them in an interactive section of the test host's gallery, not on
existing pages. Owners supply names, values, callbacks, limits and errors;
controls handle presentation and immediate feedback. No product migration
or change to `.caller-*` styles.

```mermaid
flowchart LR
    Fixture["tests/editor_app.py only"] --> Gallery["/gallery · sample data"]
    Gallery --> Owner["Control owner"]
    Owner -->|values, limits, errors| Controls["Reflex controls"]
    Tokens["#117 theme and toggle"] --> Controls
    Parts["Library icons now; #124 shared parts when available"] --> Controls
    Controls -->|change or activate| Owner
    Controls -->|semantics and live feedback| Browser["Browser and assistive technology"]
    Owner -. future product save only .-> Server["Existing server validation"]
    Server -. authoritative error .-> Owner
```

## Technical Context

- **Platform:** management web app, Python 3.15, Reflex 0.11.0 with bundled
  Radix wrappers, existing `uv.lock` and `reflex.lock`. No new dependencies.
- **Storage:** transient control state per mounted instance; no content
  storage, API, telemetry, data migration or change to theme persistence.
- **Performance:** count each edit locally within 100 ms, including multiline
  paste; one current toast and at most one dismissal timer per page.
- **Verification:** pytest, existing theme guard and contrast helpers,
  Playwright Chromium against the exported fixture, Ruff and strict mypy.
- **Scope:** five stories, both themes, WCAG 2.2 AA, three sample
  compositions. No production route or new backend path.

### Decisions and delivery order

1. Start with the fixture boundary, style mount and reusable test context.
   Add failing tests before each family. Deliver US1 actions and indicators
   first; their chips, buttons and icons support US2 fields and US3 selection.
   US4 adds one confirmation region; US5 assembles and checks the full gallery.
2. Use native semantics for buttons, links, fields and pressed options and
   restyle Reflex Radix tabs, switch, tooltip and select. An all-custom
   keyboard layer duplicates focus behaviour; library defaults alone miss
   pressed semantics, the draft trigger and directional slider steps. Use a
   native continuous range with local key and pointer quantization instead
   of rounding stored values on load. Keep the selected tab identifiable
   independently of its low-contrast gradient.
3. Use small Python-defined Reflex client components for feedback that
   cannot wait on a server event. Reject a second frontend, per-key counter
   requests and server timers: they add dependencies, latency or stale
   updates. Keep user text in props, never in generated source.
4. Import the gallery only from the fixture. Do not duplicate it per theme
   or expose it behind a product flag. Check main before integration and
   again before merge: if #188 landed, use its shared icons, cards and tiles
   directly and replace any stand-ins; otherwise keep library icons and
   plain containers and explicitly hand off that switch to #188. Preserve
   neighbouring sections and their registration. Neither wait nor copy
   #124's assets. See [research](research.md) for evidence and trade-offs.

## Constitution Check

Before research: the clarified scope fits the existing management app,
fixture and token system. After design: no exception required. These are
design checks, not approval or evidence that implementation tests have run.

| Principles | Design and required evidence |
| --- | --- |
| I, IV, VI, VIII, XVIII | No new platform, Azure dependency, quota, resource, service, Terraform, call path, agent behaviour or prompt change. No call ownership, handoff, capacity or evaluation change. |
| II, VII, XV | Treat text as untrusted: escaped text nodes, owner-controlled internal destinations, no raw HTML, content logs, telemetry or persistence. Counter and disabled state are not authorization. Keep server checks; test hostile strings, rejected inputs, no leakage and fixture isolation. Keep locks and CI scans. |
| III, V, XVI | Python/Reflex with existing client extension pattern. UI contract, diagrams, alternatives and quickstart here; update `docs/management-frontend.md` and `docs/testing.md` alongside controls. Use scoped Conventional Commits referencing #123. |
| IX (includes retired XII), XVII | Test first, including failure paths, contrast, keyboard, motion, forced colours and assistive feedback; run the [validation guide](quickstart.md). Required CI and convergence still block merge. |
| X, XI, XIII, XIV | One issue, feature directory, branch and PR. Preserve all human answers. Analyze and obtain explicit approval before code. Independent reviews and human merge only. |

**Recovery:** a missing client enhancement must not truncate text or report a
successful save. An owner error stays inline. Unmount cancels pending effects;
reverting these components and fixture registration requires no data rollback.

## Project Structure

### Documentation (this feature)

```text
specs/123-shared-ui-controls/
├── spec.md, questions.md, gates.md, checklists/requirements.md
├── plan.md, research.md, data-model.md
├── contracts/controls.md
└── quickstart.md, tasks.md
```

### Source Code (repository root)

```text
code/management/
├── management_app/
│   ├── theme.py                         # register added pairs
│   └── components/
│       ├── controls.py                  # actions, indicators and key hints
│       ├── control_fields.py            # fields, counter, inputs and textareas
│       ├── control_selection.py         # selection and numeric controls
│       ├── control_toast.py             # page-level confirmation
│       └── control_styles.py            # one scoped stylesheet
└── tests/
    ├── editor_app.py, gallery.py, gallery_controls.py
    ├── unit/test_controls.py, unit/test_theme.py
    └── browser/test_controls.py
docs/management-frontend.md, docs/testing.md
```

Keep the modules beside `frame.py`, not in page state or services. Import
only the factories needed by the owner. [Control contracts](contracts/controls.md)
define the public inputs and observable outputs; [data-model.md](data-model.md)
defines the transient state and transitions.
