# Contract: theme tokens, CSS and DOM

The interface that later Console v2 issues (#123, #124, #127, #128, #136, #168)
and the tests build on. There is no server or HTTP contract: the theme never
reaches the server.

## Python API (`management_app/theme.py`)

| Name | Type | Contract |
| --- | --- | --- |
| `Theme` | `Literal["dark", "light"]` | The two resolved themes |
| `THEMES` | `tuple[Theme, ...]` | `("dark", "light")` |
| `GLOBAL_TOKENS` | `Mapping[str, str]` | Token name (no `--`) to CSS value, the same in both themes |
| `THEME_TOKENS` | `Mapping[Theme, Mapping[str, str]]` | Per-theme values. Both themes have identical keys. |
| `alpha(hex_colour, opacity)` | `str` | `rgba(r,g,b,opacity)` of a `#RRGGBB` base. Used only inside `theme.py`. |
| `var(name)` | `str` | `"var(--name)"`. Raises `KeyError` if `name` is in neither mapping. |
| `resolve(name, theme)` | `str` | The concrete value of a token in a theme, following `var()` references. Used by tests. |
| `ContrastPair` | frozen dataclass | `foreground`, `background`, `over: tuple[str, ...]`, `kind: Literal["text", "graphic"]` |
| `TEXT_PAIRS`, `GRAPHIC_PAIRS` | `tuple[ContrastPair, ...]` | Every pair the contrast test measures in both themes |
| `NODE_STYLES` | `Mapping[str, Mapping[str, str]]` | Same keys as today. Colour values are `var(--…)`. |
| `theme_css()` | `str` | The full stylesheet described below. Deterministic, no I/O. |
| `NARROW_BREAKPOINT_PX`, `BREAKPOINT_RAIL_PX`, `SIDEBAR_WIDTH` | constants | 768, 1180, `"232px"` (today's width until #127) |

**Adding a token (later issues)**:
1. Add one entry to `GLOBAL_TOKENS`, or one entry to each theme in
   `THEME_TOKENS`.
2. Add a `ContrastPair` to `TEXT_PAIRS` or `GRAPHIC_PAIRS` for every surface
   where it carries text or is the only cue for a control.
3. Use it with `theme.var("name")`.

Never write a literal colour in `pages/` or `components/`. The guard test
fails on it.

## CSS emitted by `theme_css()`

It is placed in the document head of every route through
`rx.App(head_components=...)`.

| Selector | Contents |
| --- | --- |
| `:root` | Every global token, every light token, `color-scheme: light` |
| `@media (prefers-color-scheme: dark) { :root:not(.light) }` | Every dark token, `color-scheme: dark` |
| `:root.light` | Every light token, `color-scheme: light` |
| `:root.dark` | Every dark token, `color-scheme: dark` |
| `body` | `background: var(--glow), var(--bg)` with `background-attachment: fixed`; `color: var(--fg)`; `font: var(--fs-14)/var(--lh-body) var(--font)` |
| `:where(:focus-visible)` | `outline: 2px solid var(--focus); outline-offset: 2px; border-radius: var(--r-6) !important` (6 px corners only while focused) |
| `@media (prefers-reduced-motion: reduce)` | `*, *::before, *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; }` |
| `@media (forced-colors: active)` | `Highlight` focus outlines; `CanvasText` control borders; `Highlight` outline on `[aria-current="page"]`, `[aria-selected="true"]` and `[aria-pressed="true"]` |
| `.radix-themes` | Radix surface, overlay, font and focus variables mapped to tokens |
| `.react-flow` | xyflow background, edge, node, handle and controls variables mapped to tokens |

It contains no `@font-face`, `@import` or `url(`.

## DOM contract

| Element | Contract |
| --- | --- |
| `<html>` | Exactly one of the classes `light` or `dark` once the theme is resolved; `style.colorScheme` equal to it. Set before first paint by Reflex's pre-paint script. |
| `localStorage["theme"]` | `light`, `dark` or `system`. The only stored theme value. No cookie, no URL parameter (`?theme=` has no effect, Q4). |
| Theme button | `button[data-testid="theme-toggle"]` in the top bar, directly before the **User Profile** trigger, at every width. 34 × 34 px ghost icon button with an 18 px icon. |
| Theme button, dark theme | `sun` icon, `aria-label="Switch to light theme"` |
| Theme button, light theme | `moon` icon, `aria-label="Switch to dark theme"` |
| Theme button, activation | Click, Enter or Space switches at once, with no reload and no server event. Focus stays on the button. |
| Login, **No access**, **Role required** | No theme button (Q5). They follow the stored choice, else the OS. |
| Existing `data-testid` values, landmarks, copy and element order | Unchanged (FR-024) |
