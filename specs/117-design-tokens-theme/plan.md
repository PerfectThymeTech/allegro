# Implementation Plan: Console v2 · Design tokens and light/dark theme

**Branch**: `copilot/feature-console-v2-tokens-theme` | **Date**: 2026-12-11 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/117-design-tokens-theme/spec.md`

## Summary

Replace the management console's single light palette with the Console v2
design tokens for a dark and a light theme. All tokens come from one Python
source, `management_app/theme.py`, which renders them as one CSS block in the
document head.

Theme resolution, storage and the pre-paint class use the colour mode built
into Reflex 0.11:
- `localStorage["theme"]`;
- the `preload_color_theme` head script;
- `ThemeProvider` and `RadixThemesColorModeProvider`;
- `rx.theme(appearance="inherit")` with `default_color_mode="system"`.

So the stored choice wins, then the OS preference, and light when the OS
reports none.

A ghost icon button left of **User Profile** toggles the theme on the client
only. The design values that fail WCAG 2.1 AA change as measured in
[research.md](research.md) R4. A new `--control-line` token gives control
borders 3:1, and `--node-line` rises to 3:1, while `--line*` stay decorative.

Today's pages swap literal colours for `theme.var(...)` references and keep
their layout. A unit-test guard keeps literal colours out of pages and
components. Contrast tests run for both themes, and Playwright suites cover
the toggle, persistence, system default, first paint, reduced motion, forced
colours, focus and graph redraw.

## Technical Context

**Language/Version**: Python 3.15 (`code/management/pyproject.toml`)

**Primary Dependencies**:
- Reflex 0.11.0 with Radix Themes (`reflex_components_radix`).
- `@xyflow/react` 12.12.0, already registered in `rxconfig.py`.
- No new dependencies.

**Storage**: The browser's `localStorage["theme"]` (`light`, `dark` or
`system`), managed by Reflex. Nothing on the server.

**Testing**:
- `pytest` unit tests (`tests/unit/test_theme.py`, a new
  `tests/unit/test_theme_css.py`, `tests/unit/test_frame_components.py`).
- Playwright browser tests (`pytest.mark.browser`, a new
  `tests/browser/test_theme.py`, plus the existing suites).
- Run all of them through
  `uv run --project code/tools --locked python code/tools/scripts/ci.py <prepare|check|test>`.

**Target Platform**: Evergreen desktop and mobile browsers (Chromium,
Firefox, WebKit) that support CSS custom properties, `:focus-visible`,
`:where()`, `prefers-color-scheme`, `prefers-reduced-motion` and
`forced-colors`.

**Project Type**: Web application. This feature changes only the Reflex
management frontend (`code/management`).

**Performance Goals**:
- The first paint is already in the resolved theme (0 frames in the other
  theme).
- A theme switch is one class change with no reload and no server round trip.

**Constraints**:
- WCAG 2.1 AA (1.4.3, 1.4.11, 2.4.7) in both themes.
- No layout change (Q1).
- System fonts only, and no third-party requests.
- The theme value is never sent to the server or logged.
- Reflex only (Principle V).

**Scale/Scope**:
- About 70 tokens per theme and 25 global tokens.
- 10 page files, 4 component files, 1 state file and `rxconfig.py` /
  `management_app.py`.
- 1 new component, 2 new test modules, plus updates to 2 docs.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Assessment | Result |
| --- | --- | --- |
| I. Azure-First Platform | No hosting, identity or platform change. | ✅ Pass (N/A) |
| II. Security-First Engineering | The stored value is untrusted. Reflex accepts only `light`, `dark` or `system`, and the token CSS falls back to the OS preference when no valid class is set. No secrets, no new endpoints, no data leaves the browser (R1, R10). | ✅ Pass |
| III. Documentation as a Deliverable | `docs/management-frontend.md` gets Design Tokens with a Mermaid diagram of theme resolution, Graph Conventions, and Frame and Session; `docs/testing.md` gets the new suites. Both change in the same pull request. | ✅ Pass |
| IV. Bounded Microservices | Frontend only, no service or contract change. | ✅ Pass (N/A) |
| V. Python Backend and Reflex Frontends | Tokens are Python data rendered as CSS. Theme mode uses Reflex's built-in colour mode and pre-paint script. JavaScript changes only inside the existing `configuration_graph.py` custom code (token references and `colorMode`). | ✅ Pass |
| VI. Scalable Real-Time Call Handling | No call path is touched. | ✅ Pass (N/A) |
| VII. Structured Logging and Monitoring | No new events. A test asserts the theme isn't sent to the server, so it can't reach logs (FR-008, SC-007). | ✅ Pass |
| VIII. Terraform Infrastructure as Code | No infrastructure change. | ✅ Pass (N/A) |
| IX. Automated Tests for Functional Correctness | Contrast tests for both themes, a CSS emission test, a literal-colour guard, a toggle component test and browser tests for every user story. Existing suites keep passing. | ✅ Pass |
| X. Specification Before Code | Issue #117, `spec.md`, clarify passed. | ✅ Pass |
| XI. Humans Own Intent and Decisions | Q1–Q5 answered by @marvinbuss. Analyze findings and approval wait for a human. | ✅ Pass |
| XII. Test-First, Verifiable Acceptance | Each phase in `tasks.md` writes failing tests before the code that makes them pass. | ✅ Pass |
| XIII. One Issue, One Feature, One Branch, One Pull Request | `specs/117-design-tokens-theme/`, one branch, PR #177. | ✅ Pass |

**Post-design re-check**: Still ✅ for every principle. The design adds no
dependency, service, endpoint, log event or infrastructure.

## Design

### Theme resolution

```mermaid
flowchart TD
    load[Page request: any route, including Login and No access] --> head[Document head: token CSS + Reflex preload script]
    head --> stored{"localStorage['theme']"}
    stored -->|light or dark| cls[Set html class and color-scheme]
    stored -->|system or missing| os{"prefers-color-scheme: dark?"}
    stored -->|unknown value| media[No valid class: token CSS uses the OS media query]
    os -->|yes| dark[dark]
    os -->|no or no preference| light[light]
    dark --> cls
    light --> cls
    cls --> paint[First paint in the resolved theme]
    media --> paint
    paint --> hydrate[React hydrates: ThemeProvider and Radix root follow the same class]
    hydrate --> toggle[Theme button: toggleColorMode on the client only]
    toggle -->|store light or dark| stored2["localStorage['theme']"]
    toggle --> cls
```

### Components and files

- **`management_app/theme.py`** is the only place that holds colours.
  - `GLOBAL_TOKENS`, `THEME_TOKENS[dark|light]`, `alpha()`, `var()`,
    `ContrastPair`, `SURFACES`, `TEXT_PAIRS`, `GRAPHIC_PAIRS`.
  - `NODE_STYLES`, with `var(--…)` values and the same icons, labels and
    border styles.
  - `theme_css()`, which renders:
    - the token blocks (R2) and `color-scheme`;
    - body `background: var(--glow), var(--bg)` fixed to the viewport, with
      `color` and `font`;
    - the focus ring (R7), reduced motion (R7) and forced colours (R7);
    - the Radix variable mapping (R5) and the xyflow variable mapping (R6).
  - `FONT_FAMILY`, `FOCUS_RING` and `COLORS` are removed. Their users move to
    `var()`. `SIDEBAR_WIDTH` (232 px) and `NARROW_BREAKPOINT_PX` (768) stay
    as today's layout values (Q1). The v2 values exist as `--nav-w`,
    `--top-h` and the breakpoint tokens, for #127.
- **`management_app/management_app.py`**:
  `rx.App(..., head_components=[rx.el.style(theme.theme_css())])`.
- **`rxconfig.py`**:
  - `rx.theme(appearance="inherit", accent_color="indigo", gray_color="slate", radius="small")`;
  - `default_color_mode="system"`.
- **`components/theme_toggle.py`** (new): `theme_toggle()` (R8).
- **`components/frame.py`**:
  - `_top_bar()` inserts `theme_toggle()` before `profile_menu()`.
  - `FRAME_CSS` and inline styles use `var()`.
  - `.caller-button-primary` and the sign-in link use
    `background: var(--btn)`, `color: var(--on-btn)` (white) and
    `box-shadow: var(--btn-shadow)`.
  - The 3 px focus rules go away in favour of the global ring.
  - `frame()` drops the inline background, colour and font, because the
    body rule paints them.
- **`components/configuration_graph.py`**: R6. Node, handle and toggle colours
  come from tokens, and soft edges are dashed.
- **`components/session_warning.py`, `components/profile.py`**: colours and the
  segmented shadow (`--seg-shadow`) come from tokens.
- **`pages/agents.py`, `communities.py`, `test_console.py`, `tools.py`,
  `relationships.py`, `community_agent.py`, `dashboard.py`, `login.py`,
  `settings.py`, `status.py`**: colour-only edits to `theme.var(...)`.
  Structure, copy, landmarks and `data-testid` values stay the same.
- **`state/configuration_editor.py`**: uses `NODE_STYLES` (var values). No
  logic change.

### Token-to-today mapping (colour-only restyle)

| Today (`COLORS` key, where) | v2 token |
| --- | --- |
| `brand`, `on-brand` (`.caller-button-primary`, sign-in link) | `--btn` background, `--on-btn` (white) text, `--btn-shadow` |
| `brand`, `on-brand` (active sidebar link) | `--active-bg` background with a 3 px `--tempo` background layer on the left edge, `--fg` text, weight 600 kept |
| `brand` (editor status text, dashboard card icons) | `--fg-2` |
| `brand` (custom community link edge and arrow) | `--edge`, solid |
| `default-border` (fixed community link edge) | `--edge-soft`, dashed `6 4` as today |
| `brand-strong` (agent handover edge and arrow) | `--agent` |
| `surface` | `--surface` |
| `surface-muted` | `--nav-bg` (sidebar), `--surface-2` (elsewhere) |
| page background (`frame()`, login view) | body `--glow` over `--bg` |
| `border` | `--control-line` |
| `divider` | `--line` |
| `text`, `text-muted` | `--fg`, `--fg-muted` |
| `focus` `#1f5fbf` | `--focus` |
| `warning`, `warning-fill` | `--warn-ink`, `--warn-soft` |
| `danger`, `danger-fill` | `--danger-ink`, `--danger-soft` |
| `default-fill`, `default-border` (default node) | `--grp-def` fill, `--node-line` dashed |
| `custom-fill`, `brand` (custom node) | `--node-bg` fill, `--node-line` solid |
| `entry` (Entry label, text) | `--agent-ink` (light `--agent` is 3.77:1, too low for text) |
| configuration graph `#dce1df` dots | `--grid-dot` |
| literal colours in `pages/*.py`, `session_warning.py`, `configuration_graph.py` | the matching token by role: text `--fg*`, fills `--surface*` or `-soft`, borders `--control-line` or `--line`, state inks `--*-ink` |

[data-model.md](data-model.md) lists every token. [contracts/theme-tokens.md](contracts/theme-tokens.md)
is the contract that later v2 issues build on.

### Tests

| Test | Covers |
| --- | --- |
| `tests/unit/test_theme.py` (rewritten) | Both themes have identical token keys. Every `TEXT_PAIRS` entry is ≥ 4.5 and every `GRAPHIC_PAIRS` entry ≥ 3 in both themes, with translucent tokens blended over every `over` surface. The issue's failing pairs are asserted by name (FR-015 to FR-018). White on each `--btn` stop is ≥ 5.1. Toast inversion. `test_default_and_custom_nodes_differ_in_fill_icon_and_label[dark|light]`. Unreachable and Invalid keep their icon and label. `var()` rejects unknown names. |
| `tests/unit/test_theme_css.py` (new) | `theme_css()` emits `:root`, `:root.dark`, `:root.light`, the `prefers-color-scheme` fallback, `color-scheme`, the 2 px focus rule, `prefers-reduced-motion` and `forced-colors` blocks, and the Radix and xyflow mappings. It also holds the literal-colour guard over `pages/` and `components/` (R9) and a check that `theme_css()` has no `@font-face`, `url(` or `@import`. |
| `tests/unit/test_frame_components.py` | `theme_toggle()` renders an icon button with `data-testid="theme-toggle"`, both names and both icons, and `toggleColorMode` as its click handler. The top bar places it before the profile trigger. |
| `tests/browser/test_theme.py` (new) | System default (`color_scheme` light and dark) on `/` and on the Login view. Toggle by click, Enter and Space: no reload, focus kept, name and icon updated. Persistence across reload, a new tab and sign-out and sign-in; a fresh context with no stored value follows the system. First paint (html class and body background at `DOMContentLoaded`, before hydration) on Login, **No access** and **Role required**. `color-scheme`. Focus outline (2 px, `--focus`, offset 2 px) on the sign-in link, the Menu button, a graph node toggle and the profile dialog. `reduced_motion="reduce"` leaves no running animations or transitions. `forced_colors="active"` keeps outlines and borders. Graph grid, nodes and edges redraw on a switch. The Radix dialog follows the dark theme. An open profile dialog and a running text test session survive a switch. The primary actions use the `--btn` gradient with white text, and inputs, selects and textareas use `--control-line` borders. Each User Story 5 view has the same test ids, landmarks and visible text in light and dark. Menu below 768 px in both themes. No websocket frame or request carries the theme, and no external or font requests. |
| Existing browser suites | `test_frame`, `test_shell`, `test_configuration_editor`, `test_test_page`, `test_status_page`, `test_settings_page`, `test_test_console_formatting` keep passing unchanged in the default theme. They contain no colour assertions today. |

## Project Structure

### Documentation (this feature)

```text
specs/117-design-tokens-theme/
├── plan.md              # This file
├── research.md          # Phase 0 decisions and contrast measurements
├── data-model.md        # Tokens, theme preference and contrast pairs
├── quickstart.md        # How to validate the feature end to end
├── contracts/
│   └── theme-tokens.md  # Token, CSS and DOM contract for later v2 issues
└── tasks.md             # Phase 2 output (/speckit-tasks)
```

### Source Code (repository root)

```text
code/management/
├── rxconfig.py                          # Radix appearance "inherit", default_color_mode "system"
├── management_app/
│   ├── management_app.py                # head_components: token CSS
│   ├── theme.py                         # tokens, pairs, NODE_STYLES, theme_css()
│   ├── components/
│   │   ├── theme_toggle.py              # new: top-bar theme button
│   │   ├── frame.py                     # top bar toggle, token CSS, primary button
│   │   ├── configuration_graph.py       # xyflow tokens, colorMode, dashed soft edges
│   │   ├── session_warning.py           # token colours
│   │   └── profile.py                   # token colours
│   ├── pages/                           # colour-only edits
│   └── state/configuration_editor.py    # NODE_STYLES var values
└── tests/
    ├── unit/test_theme.py               # two-theme contrast and node tests
    ├── unit/test_theme_css.py           # new: CSS emission and literal-colour guard
    ├── unit/test_frame_components.py    # theme toggle
    └── browser/test_theme.py            # new: toggle, persistence, first paint, motion, focus
docs/
├── management-frontend.md               # Design Tokens (Mermaid), Graph Conventions, Frame and Session
└── testing.md                           # new suites
```

**Structure Decision**: Only the existing Reflex management application in
`code/management` and its tests change, plus the two docs. No new project,
package or dependency.

## Risks

- **Dev-mode reset** (R1): browser tests seed `last_compiled_theme` along with
  `theme`, or use the toggle.
- **Radix variable names** (R5): a later Radix release can rename them. The
  browser dialog test catches a light dialog in the dark theme.
- **xyflow variable names** (R6): the graph redraw browser test checks the
  computed grid fill and edge stroke after a switch.
- **The focus `border-radius`** (R7) applies only where no radius is set,
  thanks to `:where()`. Visual checks in the browser suite cover the sign-in
  link and the Menu button.

## Complexity Tracking

No constitution violations; nothing to justify.
