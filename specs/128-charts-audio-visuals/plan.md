# Implementation Plan: Console v2 charts and audio visuals

**Branch**: `copilot/feature-console-v2-charts-audio-visuals` | **Date**: 2026-12-18 | **Spec**: [#128](spec.md)

## Summary

Build reusable Reflex components and demonstrate them only on the existing
fixture `/gallery`. Use the same validated values for geometry, visible text
and accessible equivalents. The human confirmed the combined peak on the
plot and the legend in the header ([Q1](questions.md#q1-reading-the-traffic-peak)).

## Technical Context

- **Platform:** management web app, Python 3.15 and locked Reflex 0.11.0;
  pytest and the existing Playwright gallery. No storage or server events.
- **Traffic:** derive SVG paths from aligned observations in linear time.
  Scale only geometry, with non-scaling strokes. Position normal-size ticks
  and peak text over the plot. Reserve label space, clamp edge labels and
  thin intermediate ticks at narrow widths, never table rows. Match the
  boundary line styles to the header legend. Use native details/summary for
  “Show data” outside the named image.
- **Resize:** follow the Reflex component pattern in `controls.py`. Measure
  on mount, observe the plot container and apply only the last width after
  a short quiet period for label layout. Ignore unchanged or zero widths;
  disconnect and cancel queued work on unmount. No global listeners, new data
  requests or replacement of the focused disclosure. Theme variables repaint
  without recalculating data.
- **Comparisons:** reuse `meter` and `MeterSegment` for shares and percentiles.
  Use semantic tables, ordered trace rows and proportional sequence segments.
  Put names and values in text once. Use `theme.var` tokens, strong boundaries
  and explicit warning and agreement labels. Check composited colours, not
  isolated tokens. Keep table overflow local and keyboard reachable.
- **Audio:** map peaks once to decorative bars. Use scoped CSS-only staggered
  wave and dot animations under `no-preference`, ending within five seconds
  including delays. Base styles show static bars and fully visible dots.
- **Scale:** exercise 24 paired counts and a 66-bar clip together; check the
  120-peak bound before rendering. No device or benchmark project.

## Constitution Check

**Constitution v7, before and after design:** Standard track (X). Several
components share accessibility and data correctness risks, but only synthetic
fixtures are rendered. No new access, live effects, infrastructure, external
interface, model behavior or material cost. No Enhanced deferral or exception.

- **II, VII, XV:** treat inputs as untrusted, reject invalid geometry without
  echoing values, and never log, transmit to telemetry or retain peaks. No
  package changes. Real audio remains outside this approval.
- **III, V, XVI, XVII:** document the Reflex interfaces, use existing tokens
  and primitives, and test WCAG 2.2 AA in both themes. No new boundary or flow
  to diagram. `docs/library-decisions.md` is unchanged: no library added.
- **IX, XI, XIII, XIV:** one issue and PR. Obtain explicit intent approval
  before code. Write tests first or alongside each change. Require affected
  builds, lint, types, tests, security scans, CI including SDD gates and
  independent code and spec reviews before human merge. Check publication
  controls and holds before merge; no release or activation is authorized.

## Project Structure

### Documentation (this feature)

[Decisions](research.md) · [Data rules](data-model.md) ·
[UI contract](contracts/visuals.md) · [Verification](quickstart.md) · [Tasks](tasks.md)

### Source Code (repository root)

- `code/management/management_app/components/`: `charts.py` for chart
  factories and calculations, `audio_visuals.py` for clip and activity
  visuals, `__init__.py` for public exports. No fixtures in this package.
- `code/management/tests/`: `gallery_visuals.py` composed by `gallery.py`;
  `unit/test_charts.py`, `unit/test_audio_visuals.py` and the existing
  `browser/test_display.py` host. Leave `editor_app.py` registration intact.
- Update `docs/management-frontend.md` and `docs/testing.md` with the code.

## Recovery and handoff

Revert the new exports, components and fixture section together; there is
no migration or data cleanup. Recheck the existing gallery and product
export. Page owners must verify real data, layout, permissions, media
lifecycle and accessibility in their own PRs before release. The component
owner may refine visual polish after merge, not defer defects.
