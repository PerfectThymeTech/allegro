# Quickstart: validate Console v2 design tokens and theme

How to prove the feature works. Contracts are in
[contracts/theme-tokens.md](contracts/theme-tokens.md); tokens and pairs are
in [data-model.md](data-model.md).

## Prerequisites

- `uv` and the repository checkout (see `docs/development-setup.md`).
- Prepared Chromium for the browser suites (`ci.py prepare`).

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
```

## Automated checks

```bash
# Lint, format, types and the unit tests
uv run --project code/tools --locked python code/tools/scripts/ci.py check

# Every suite, including the Playwright browser suites
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

To run only this feature's tests:

```bash
uv run --directory code/management python -m pytest tests/unit/test_theme.py tests/unit/test_theme_css.py tests/unit/test_frame_components.py
uv run --directory code/management python -m pytest -m browser tests/browser/test_theme.py
```

`tests/conftest.py` marks unit tests `quick` automatically, so
`uv run --project code/tools python code/tools/scripts/ci.py quick` runs them too.

Expected outcome:

| Suite | Proves |
| --- | --- |
| `tests/unit/test_theme.py` | Every text pair ≥ 4.5:1 and every graphic pair ≥ 3:1 in both themes, including the issue's failing pairs; both themes have the same tokens; default and custom nodes differ in both themes (SC-001) |
| `tests/unit/test_theme_css.py` | Pre-paint selectors, `color-scheme`, focus ring, reduced motion, forced colours, no font or external URLs (SC-008), and no literal colour in `pages/` or `components/` (SC-002) |
| `tests/unit/test_frame_components.py` | Theme button names, icons, test id, client-side handler and position |
| `tests/browser/test_theme.py` | System default (SC-003), toggle by mouse and keyboard (SC-004), persistence, first paint on every view, focus, reduced motion (SC-005), forced colours, graph redraw, dialog theme, narrow menu, nothing sent to the server and no external or font requests (SC-007, SC-008) |
| Existing browser suites | Layout, copy, landmarks and test ids unchanged (FR-024, SC-006) |

## Manual checks

Run the management app locally (`docs/development-setup.md`) and open it in a
fresh browser profile.

1. With the OS set to light, open `/`. The Login view is light. Set the OS to
   dark and reload: it is dark, with no flash of light.
2. Sign in. Press Tab until the theme button left of **User Profile** has a
   2 px focus outline. Press Enter: the theme switches without a reload, the
   icon changes between sun and moon, and a screen reader announces the new
   name.
3. Reload, open a second tab, and sign out and in again. The chosen theme
   stays. In DevTools, `localStorage.theme` holds it, and the Network panel
   shows no request or websocket frame that carries it.
4. Open the Community and Agent page. Switch theme: the dot grid, nodes and
   edges change colour at once, and default nodes stay dashed with a lock
   icon.
5. Open the profile dialog in the dark theme: it is dark.
6. Emulate `prefers-reduced-motion: reduce` (DevTools → Rendering) and load a
   page with a spinner: nothing moves.
7. Emulate `forced-colors: active`: focus outlines, control borders and the
   selected sidebar item stay visible.
8. Narrow the window below 768 px and open **Menu** in both themes.
9. Set `localStorage.theme = "foo"` and reload: the page follows the OS
   preference with no flash.
