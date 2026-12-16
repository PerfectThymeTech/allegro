# Validate #124 after implementation

From the repository root with uv and the prerequisites in
`docs/development-setup.md`, use the existing locked environments. Prepare
Chromium and the frontend once. Run owned browser suites serially; the host
builds its own SSR frontend, creates local fixture sessions and tears down.
Do not add a gallery route to the product to run these checks.

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py frontend
uv run --directory code/management --locked python -m pytest tests/unit/test_display.py tests/unit/test_theme.py tests/unit/test_theme_css.py tests/unit/test_status_state.py
uv run --directory code/management --locked python -m pytest -m browser tests/browser/test_display.py tests/browser/test_status_page.py
```

## Expected results

1. In the fixture `/gallery`, use the existing switch. Both themes show
   the full catalogue and the dataset table, Service health and conversation
   examples. No fixture route appears in the product. Check 1181, 1180 and
   320 CSS px, including long content and horizontal table scrolling.
2. In both themes compare all 52 gallery icons by name with the
   [original SVG definitions](https://github.com/PerfectThymeTech/allegro/pull/188#issuecomment-7712461953).
   Check geometry at each size, including the filled, unstroked `i-play`
   triangle and `i-more` dots. No design icon may use a Lucide substitute.
   Confirm 4.5:1 text and 3:1 graphics, including translucent backgrounds,
   warn segments and the target. Check forced colours and reduced motion.
3. Follow the [keyboard matrix](contracts/display.md#selectable-grid).
   Check a second grid is unaffected, removal clears selection and empty
   rows cannot be selected. With a screen reader verify column headers,
   selection, separate pressed list buttons, headings, facts, KPI judgement,
   check states, meter text, timeline order and the Audit log name. At zoom
   check focus remains visible and unobscured, with AA target sizes or spacing.
4. Exercise independent fixture areas. With a controlled browser clock,
   check no status at 999 ms, status at 1,000 ms if still pending, no late
   flash on early completion, repeated failure then recovery via Retry, and
   no sibling reload. Check empty and inline notices. Error details must
   not appear in text or accessible names.
5. With a fixed 2026 clock and Berlin zone, check `2026-11-11T10:00:00Z`
   renders `11 Nov, 11:00:00 CET` on `/status`. Verify last call prefixes,
   last success and absence labels. Repeat across local midnight, New Year,
   DST and a fractional offset with a 12-hour browser locale. Invalid input
   shows `–`. Refresh updates times without a layout or API change.
6. Follow the [handoff table](contracts/display.md)
   against the latest base. Verify actual shared controls, icons and card/tile
   structure, not just matching labels, when both features are present.

## Regression gates

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

Require passing checks including existing editor, Status and theme journeys;
only Status time expectations change. The quick tier alone does not run the
browser tests. Record manual accessibility results and merge-order evidence
on the PR before release.
