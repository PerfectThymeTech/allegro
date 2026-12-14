# Research: Console v2 · Design tokens and light/dark theme

Phase 0 of the plan. Each entry gives the decision, the reason and the
alternatives that were rejected. The spec has no open `[NEEDS CLARIFICATION]`
markers; these entries settle the technical unknowns.

## R1. Theme resolution, storage and pre-paint: Reflex's built-in colour mode

- **Decision**: Use the colour mode that ships with Reflex 0.11.0 (the pinned
  version in `code/management/uv.lock`):
  - The pre-paint head script `reflex.utils.misc.preload_color_theme`, which the
    compiler always adds to the document head.
  - `ThemeProvider` (`.web/utils/react-theme.js`), which keeps the choice in
    `localStorage["theme"]` as `light`, `dark` or `system`. It follows
    `prefers-color-scheme` live when the value is `system`, and sets the `light`
    or `dark` class and `style.colorScheme` on `<html>`.
  - `RadixThemesColorModeProvider`, which puts the same class on the Radix root.

  Set `rx.theme(appearance="inherit", ...)` in `rxconfig.py` and
  `default_color_mode="system"` in `rx.Config`. With `inherit`,
  `_resolve_default_color_mode` (in `reflex/compiler/compiler.py`) uses the
  config value. With `system`, a first visit resolves to the OS preference,
  and to light when the OS reports none, because `matchMedia` then reports no
  dark preference (FR-005, Q2).
- **Rationale**: This is Reflex code, not custom JavaScript (Principle V). It
  already runs before React hydrates, so the first paint is in the stored
  theme (FR-009), and it already handles a missing key and OS changes while
  the page is open (Edge Cases). The value never leaves the browser, because
  `rx.toggle_color_mode` runs as a client-side call to `toggleColorMode` and
  sends no state event over the websocket (FR-008).
- **Alternatives considered**:
  - A custom `allegro-theme` key with a custom `data-theme` script. It
    duplicates Reflex's provider, so the two could disagree and Radix
    components would not follow (rejected).
  - Keep `appearance="light"` and toggle `appearance` through state. The choice
    would go through a server state event and the first paint would be light
    (rejected).
- **Caveats**:
  - In dev mode (`reflex run --env dev`, used by the browser suites through
    `code/tools/scripts/smoke.py`), `ThemeProvider` resets the stored theme to
    the default on the first load of a fresh browser profile
    (`last_compiled_theme`). Browser tests that seed a stored theme MUST also
    seed `last_compiled_theme="system"`, or choose the theme with the toggle.
    Production builds skip that branch.
  - For an unknown stored value (`foo`), the pre-paint script adds class `foo`,
    and `ThemeProvider` then falls back to the default with a local
    `console.error`. To keep the first paint right, the token CSS (R2) chooses
    the theme from `prefers-color-scheme` when `<html>` has neither `light` nor
    `dark`. The console message stays in the browser: the management app sends
    no browser telemetry, because no Application Insights or console capture
    exists in `management_app/`.

## R2. Token emission: one CSS block from `theme.py`, in the document head

- **Decision**: `theme.py` keeps the token values as Python data and renders
  one CSS string with `theme_css()`. `management_app.py` passes it to
  `rx.App(head_components=[rx.el.style(theme_css())])`, so it sits in the
  document head next to Reflex's pre-paint script on every route, including
  Login, **No access** and **Role required**. Selectors:
  - `:root` holds the global tokens and the light theme.
  - `@media (prefers-color-scheme: dark) { :root:not(.light) { dark } }`
    covers the time before or without a valid class.
  - `:root.dark` holds the dark theme.
  - `:root.light` and `:root.dark` also set `color-scheme` (FR-010).
- **Rationale**: Head CSS is parsed before the body paints, so the pre-paint
  class takes effect at once. The CSS lives in a style element that React
  renders inside `frame()`, so it would not exist before hydration and would
  cause a flash. A theme switch only changes one class, so every
  `var(--token)` consumer, including SVG and xyflow (R6), updates without a
  reload (FR-012).
- **Alternatives considered**:
  - A generated `assets/theme.css` stylesheet. It adds a build artifact and a
    second request for the same result (rejected).
  - Keep the CSS in `FRAME_CSS`. It is rendered by React, so it isn't in the
    pre-paint head (rejected).

## R3. Token mechanism for later issues

- **Decision**: `theme.py` exposes:
  - `GLOBAL_TOKENS` (fonts, layout sizes, gradients, literal design colours,
    radius, type and spacing scales).
  - `THEME_TOKENS: dict[Theme, dict[str, str]]`, which must have identical keys
    for `dark` and `light`.
  - `alpha(base, opacity)`, which derives the `-soft`, `-line` and `-ghost`
    tokens from their base.
  - `var(name) -> "var(--name)"`, which raises `KeyError` for an unknown token.
  - `TEXT_PAIRS` and `GRAPHIC_PAIRS` as `ContrastPair` records
    (`foreground`, `background`, `over`).

  Later issues add a token by adding one entry per theme and a pair (FR-004).
  Pages and components use only `theme.var(...)`.
- **Rationale**: One source for CSS and tests. A misspelt token fails at
  import or test time instead of rendering as an unset variable.
- **Alternatives considered**: Hand-written CSS with a parallel Python list for
  the tests. Two sources drift apart (rejected).

## R4. Contrast fixes (FR-014 to FR-018, Q3)

Measured with WCAG 2.1 relative luminance. Translucent tokens are blended over
each surface first. The **surface set** is `--bg`, `--nav-bg`, `--surface`,
`--surface-2`, `--surface-3`, `--canvas-bg`, and `--top-bg` blended over
`--bg`. Graph node outlines are measured against the canvas, the canvas under
`--grp-bg` and `--grp-def`, `--surface-2` and `--surface-3`. Each fix keeps the
token's hue: it mixes the design value towards white (dark theme) or towards
`--fg` or black (light theme) in 1/300 steps, and stops at the first value
with a margin (≥ 3.10:1 for graphics, ≥ 4.60:1 for text), so rounding can't
drop it below the threshold.

| Token | Theme | Design | New | Worst before → after |
| --- | --- | --- | --- | --- |
| `--edge` | dark | #55659A | #6876A5 | 2.47 → 3.14 |
| `--edge-soft` | dark | #3F4D80 | #6B769D | 1.72 → 3.12 |
| `--edge` | light | #93A0C0 | #7A85A4 | 2.21 → 3.10 |
| `--edge-soft` | light | #B5BED4 | #7D859C | 1.57 → 3.11 |
| `--control-line` (new) | dark | — | #6B76A0 | → 3.14 |
| `--control-line` (new) | light | — | #7E859B | → 3.11 |
| `--node-line` | dark | #2E3B6B | #6C7699 | 1.46 → 3.12 |
| `--node-line` | light | #D2D9E9 | #7F8599 | 1.34 → 3.10 |
| `--warn` | light | #D97706 | #C96E06 | 2.69 → 3.10 |
| `--ok` | light | #16A34A | #159946 | 2.79 → 3.13 |
| `--fg-subtle` | dark | #808CB3 | #8894B8 | 4.20 → 4.63 |
| `--fg-subtle` | light | #5F6B8F | #5D688C | 4.45 → 4.64 |
| `--warn-ink` | light | #B45309 | #9F4908 | 3.85 → 4.66 |
| `--ok-ink` | light | #15803D | #137136 | 3.84 → 4.63 |
| `--voice-ink` | light | #0E7490 | #0D6B85 | 4.07 → 4.61 |
| `--agent-ink` | light | #047857 | #047051 | 4.15 → 4.62 |

Notes:

- Ink values are measured both on their soft fill over every surface and
  directly on every surface, so FR-018's surface-3 pairs are **fixed**; no pair
  is banned. Light `--voice-ink` and `--agent-ink` on their soft fills over
  `--surface-3` were not in the issue's list, but they fail FR-014, so they are
  fixed too.
- The light `-soft`, `-line` and `-ghost` tokens of warn and ok derive from
  the new base value.
- The "INT" environment tag is not on today's pages; it arrives with #127.
  Because every ink-on-soft pair passes on every surface, including the top
  bar, the tag passes whichever family it uses.
- `--line`, `--line-soft` and `--line-strong` keep the design's values. They
  are decorative and are not graphic pairs (Q3).
- At 3:1, `--edge-soft` is nearly as dark as `--edge`. Soft edges therefore
  differ by a dashed stroke, not by colour alone (Graph Conventions).
- Unchanged values that already pass:
  - `--focus`: dark ≥ 8.37, light ≥ 3.11.
  - White on the `--btn` stops: 5.70, 5.17 and 5.36.
  - `--fg`, `--fg-2` and `--fg-muted`: ≥ 6.22 on every surface.
  - Dark ink-on-soft: ≥ 5.91.
  - Light text, tool and danger inks: ≥ 4.79.

## R5. Library components follow the theme (FR-011)

- **Decision**: Radix Themes uses `appearance="inherit"`. Its dark styles apply
  through the `.dark` class on `<html>` and on the Radix root (R1). That
  includes portalled dialogs, selects and popovers, because they inherit
  rather than force `light`. The theme CSS maps the Radix variables that show
  as surfaces to the tokens:
  - `--color-background` and `--color-panel-solid` to `--surface`;
  - `--color-overlay` to `--scrim`;
  - `--default-font-family` to `--font`;
  - `--focus-8` to `--focus`.

  The accent changes from `teal` to `indigo` and the gray from `gray` to
  `slate`, which are closest to the v2 hues. #123 restyles the components
  themselves.
- **Alternatives considered**: Keep `appearance="light"`. Dialogs would stay
  light in the dark theme (rejected).

## R6. Drawn graphics: xyflow and SVG through CSS variables (FR-012)

- **Decision**: In `components/configuration_graph.py`:
  - `Background` gets `color: "var(--grid-dot)"`. xyflow stores it in
    `--xy-background-pattern-color-props`, which the SVG pattern's `fill`
    reads, so it updates on a class change.
  - `.react-flow` gets `--xy-background-color: var(--canvas-bg)`,
    `--xy-edge-stroke: var(--edge)` and the node, handle and controls
    variables from tokens.
  - xyflow's `colorMode` follows the resolved theme, read from Reflex's
    `ColorModeContext`, instead of the fixed `"light"`.
  - Node fills, borders and label colours come from `theme.NODE_STYLES`, whose
    values are `var(--…)` references.
- **Rationale**: No redraw code is needed. CSS variables recompute on the
  class change, and SVG `fill` and `stroke` set through CSS custom properties
  follow them.
- **Alternatives considered**: Re-render the graph on a theme event. That
  needs a custom event bus and keeps literal colours in JavaScript (rejected).

## R7. Focus ring, reduced motion and forced colours (FR-019 to FR-021)

- **Focus**: The rule is
  `:where(:focus-visible) { outline: 2px solid var(--focus); outline-offset: 2px; border-radius: var(--r-6) !important; }`.
  Review (r4900551564) found that with a plain radius a component's own
  radius (the graph collapse button's 4 px, for example) won, so the ring
  lost its 6 px corners. `!important` enforces them, but only while the
  element matches `:focus-visible`; the resting radius comes back once focus
  moves on. The rule replaces the 3 px `#1f5fbf` rules in `FRAME_CSS` and
  `configuration_graph.py`.
- **Reduced motion**: The rule is
  `@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; } }`.
  A Radix spinner then shows as a static ring. It keeps its `role="status"` and
  label, so the content is unchanged.
- **Forced colours**: The rule is `@media (forced-colors: active)`:
  - `:focus-visible` gets `outline-color: Highlight`;
  - controls (`input`, `select`, `textarea`, `button`, `[role="combobox"]`,
    `.caller-node`) get `border: 1px solid CanvasText`;
  - `[aria-current="page"]`, `[aria-selected="true"]` and
    `[aria-pressed="true"]` get `outline: 2px solid Highlight`.

  The system palette replaces token colours. Without these rules, borders
  drawn only with background colours would vanish.

## R8. Theme button (FR-006, FR-007)

- **Decision**: A new `components/theme_toggle.py` with `theme_toggle()`: an
  `rx.icon_button` built as follows.
  - `variant="ghost"`, 34 × 34 px.
  - The icon is `rx.color_mode_cond(light=rx.icon("moon", size=18), dark=rx.icon("sun", size=18))`.
  - `aria_label` is
    `rx.color_mode_cond(light="Switch to dark theme", dark="Switch to light theme")`;
    `title` repeats the name.
  - `on_click=rx.toggle_color_mode`, `data_testid="theme-toggle"`.

  `_top_bar()` places it directly before `profile_menu()`. A native `<button>`
  activates on Enter and Space and keeps focus, because only its children and
  label change.
- **Alternatives considered**: `rx.color_mode.button`. Its icon and name
  semantics don't match the spec, which names the action and not the state
  (rejected).

## R9. Literal-colour guard (FR-003)

- **Decision**: A unit test scans every `.py` file under
  `management_app/pages/` and `management_app/components/`. It fails on hex
  colours inside string literals (`#` followed by 3, 4, 6 or 8 hex digits,
  then a non-word character), on `rgb(`, `rgba(`, `hsl(` and `hsla(`, and on
  the CSS named colours `white`, `black` and `transparent` used as colour
  values. The test reports file and line. `theme.py` is the only place colours
  live. Anchors such as `#main` aren't hex, and the regex needs a colour-length
  run, so ordinary fragments pass.
- **Alternatives considered**: A lint plugin. It is new tooling, and the repo
  adds none without need (rejected).
- **Review coverage**: The guard walks subpackages and checks CSS colour
  keywords and modern colour functions in Python, CSS and JavaScript style
  values. URL fragments and ordinary UI text are not style values.

## R10. Privacy and logging (FR-008, SC-007)

- **Decision**: No server code reads or logs the theme, and `toggleColorMode`
  is client-side (R1). A browser test records every websocket frame and HTTP
  request while switching themes, and asserts that none contains
  `"theme"`, `dark` or `light` as a value. Server logs need no change.
- **Alternatives considered**: None. The constraint is absolute.

## R11. Fonts (FR-026)

- **Decision**: `--font`, `--font-d` and `--mono` name only locally installed
  families, with system fallbacks. There is no `@font-face` and no font link.
  A browser test asserts that no request goes to an external origin, and none
  to a font file.
