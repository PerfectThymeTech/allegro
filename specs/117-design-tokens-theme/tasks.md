# Tasks: Console v2 · Design tokens and light/dark theme

**Input**: Design documents from `specs/117-design-tokens-theme/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/theme-tokens.md](contracts/theme-tokens.md), [quickstart.md](quickstart.md)

**Tests**: Required. The spec (FR-027) and the constitution (Principles IX and
XII) ask for them, so every phase writes failing tests before the code that
makes them pass.

**Organization**: Tasks are grouped by user story. Each phase is at most 10
tasks, so one implement session can finish one phase.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an
  unfinished task).
- **[Story]**: The user story the task belongs to (US1 to US5).
- All paths are relative to the repository root. `code/management/` is the
  management application.

## Phase 1: Setup (Shared Infrastructure)

No setup tasks. The feature adds no project, package, dependency or tool
(plan.md, Technical Context).

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Build the token mechanism and the pre-paint CSS that every story
uses. Today's `COLORS`, `FONT_FAMILY` and `FOCUS_RING` stay until T024, so
the pages keep working after each commit.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T001 [P] Add failing tests for the token API to `code/management/tests/unit/test_theme.py`: `THEMES == ("dark", "light")`; `THEME_TOKENS["dark"]` and `THEME_TOKENS["light"]` have identical keys and no key is also in `GLOBAL_TOKENS` (data-model.md Design token.name, Design token.scope); `var("surface-2") == "var(--surface-2)"` and `var("nope")` raises `KeyError`; `alpha("#22D3EE", 0.13) == "rgba(34,211,238,0.13)"`; `resolve()` follows `var()` references; every token in data-model.md Design token tables exists with its listed value (Design token.value), including the literal design colours of FR-002 and the radius, type, weight and spacing scales (FR-001). Keep the existing tests in the file passing.
- [X] T002 [P] Add failing tests to a new `code/management/tests/unit/test_theme_css.py` for `theme_css()` (contracts/theme-tokens.md, CSS emitted by `theme_css()`). It must emit:
  - `:root` with every global and light token and `color-scheme: light`;
  - `@media (prefers-color-scheme: dark)` with `:root:not(.light)` and the dark tokens;
  - `:root.light` and `:root.dark`, each with its `color-scheme` (FR-010);
  - the `body` rule painting `var(--glow), var(--bg)` fixed, with `var(--fg)` and `var(--font)` (FR-025).

  It must contain no `@font-face`, `@import` or `url(` (FR-026), and the same call must return the same string.
- [X] T003 Implement `Theme`, `THEMES`, `GLOBAL_TOKENS`, `THEME_TOKENS`, `alpha()`, `var()` and `resolve()` in `code/management/management_app/theme.py`. Use the values in data-model.md Design token tables (Design token.value, including the `†` fixes from research.md R4 and the `*` tokens `control-line`, `toast-bg` and `toast-fg`), and derive every `-soft`, `-line` and `-ghost` token with `alpha()` from its base. Keep `COLORS`, `TEXT_PAIRS`, `GRAPHIC_PAIRS`, `NODE_STYLES`, `FONT_FAMILY`, `FOCUS_RING`, `SIDEBAR_WIDTH` and `NARROW_BREAKPOINT_PX` unchanged for now, and add `BREAKPOINT_RAIL_PX = 1180`. T001 passes.
- [X] T004 Implement `theme_css()` in `code/management/management_app/theme.py`: the token blocks, the `prefers-color-scheme` fallback, `color-scheme` and the `body` rule (research.md R2). T002 passes.
- [X] T005 Wire the theme into Reflex:
  - `code/management/management_app/management_app.py`: add `head_components=[rx.el.style(theme.theme_css())]` to the `rx.App(...)` in `create_app()`.
  - `code/management/rxconfig.py`: change `rx.theme(appearance="light", accent_color="teal", gray_color="gray", ...)` to `appearance="inherit", accent_color="indigo", gray_color="slate"`, and set `default_color_mode="system"` on `rx.Config` (research.md R1, R5; data-model.md Theme preference.Default).
  - Run `uv run --project code/tools --locked python code/tools/scripts/ci.py check`.

**Checkpoint**: Every route serves the token CSS in its head, and `<html>` gets `light` or `dark` before first paint.

---

## Phase 3: User Story 1 - The console opens in my preferred theme and remembers my choice (Priority: P1) 🎯 MVP

**Goal**: The console follows the stored choice, then the OS, else light. The top-bar button switches theme on the client and the choice persists in this browser only.

**Independent Test**: With no stored choice and Playwright `color_scheme` set to light or dark, the console and the Login view open in that theme. The theme button switches it by click, Enter or Space without a reload. The choice survives a reload, a new tab, and sign-out and sign-in, and is never sent to the server.

### Tests for User Story 1

- [X] T006 [P] [US1] Add failing tests to `code/management/tests/unit/test_frame_components.py` for `theme_toggle()` (contracts/theme-tokens.md, DOM contract):
  - it renders an icon button with `data-testid="theme-toggle"`, ghost variant and 34 px size;
  - it shows the `sun` icon with `aria-label` "Switch to light theme" in dark, and the `moon` icon with "Switch to dark theme" in light;
  - its click handler is `toggleColorMode` with no server event;
  - `_top_bar()` renders it immediately before the profile trigger.
- [X] T007 [P] [US1] Add failing browser tests in a new `code/management/tests/browser/test_theme.py` (marker `browser`, owned host from `tests/editor_app.py`). Seed `localStorage.last_compiled_theme = "system"` wherever a test seeds `theme` (research.md R1). The tests cover:
  - Playwright `color_scheme` light and dark with no stored value: `/` and the Login view render in that theme, and `no-preference` renders light (FR-005; data-model.md Theme preference.Default, Theme preference.Resolved theme).
  - Changing the emulated OS preference while `theme` is `system` switches the open page.
  - Click, Enter and Space on `theme-toggle` switch the theme with no navigation. Focus stays on the button, and its icon and `aria-label` update (FR-007).
  - The theme persists across a reload, a new tab and sign-out followed by sign-in (FR-008; data-model.md Theme preference.Storage, Theme preference.Cleared by sign-out).
  - At `DOMContentLoaded`, before hydration, `<html>` already has the stored class on Login, **No access** and **Role required** (FR-009).
  - `getComputedStyle(document.documentElement).colorScheme` matches (FR-010).
  - `?theme=dark` has no effect (FR-013).
  - `localStorage.theme = "foo"` follows the OS preference.
  - A chosen theme persists across pages in the same browser context, and a fresh browser context with no stored value follows the OS preference (Edge Cases, private browser window).
  - No websocket frame or HTTP request carries the theme value while switching (FR-008, SC-007; data-model.md Theme preference.Sent to the server).
  - The button is present at 1280 px and 767 px widths and absent on Login and **No access** (FR-006).

### Implementation for User Story 1

- [X] T008 [US1] Create `code/management/management_app/components/theme_toggle.py` with `theme_toggle()` per research.md R8: an `rx.icon_button` with `rx.color_mode_cond` icons and `aria_label`, a matching `title`, `on_click=rx.toggle_color_mode`, `variant="ghost"`, 34 px and `data_testid="theme-toggle"`. Its colours come from `theme.var(...)` only (data-model.md Theme preference.Values: the button stores only `light` or `dark`).
- [X] T009 [US1] In `code/management/management_app/components/frame.py`, insert `theme_toggle()` in `_top_bar()` directly before `profile_menu()`, visible at every width, without changing other elements, order or test ids (FR-006, FR-024). T006 and T007 pass.

**Checkpoint**: User Story 1 works on its own: theme resolution, toggle and persistence.

---

## Phase 4: User Story 2 - Everything is readable in both themes (Priority: P1)

**Goal**: Every text, chip, badge, control border, graph line and focus outline meets WCAG 2.1 AA in both themes, and library components and drawn graphics follow the theme.

**Independent Test**: The contrast test passes for both themes, including the issue's named failing pairs. The browser suite shows the graph, the Radix dialog and the narrow Menu in both themes, with a visible 2 px focus ring.

### Tests for User Story 2

- [X] T010 [US2] Rewrite the contrast tests in `code/management/tests/unit/test_theme.py` for both themes:
  - Every `TEXT_PAIRS` entry is ≥ 4.5:1 and every `GRAPHIC_PAIRS` entry is ≥ 3:1. The test resolves tokens with `resolve()` and blends translucent colours over each surface in `over`, in order (data-model.md Contrast pair.foreground, Contrast pair.background, Contrast pair.over, Contrast pair.kind).
  - The pair set covers every row of the data-model.md Contrast pair table.
  - Named regression tests cover the FR-015 to FR-018 pairs.
  - White is ≥ 5.1:1 on each `btn` stop (FR-022), and `toast-fg` on `toast-bg` passes.
  - `line`, `line-soft` and `line-strong` are not in `GRAPHIC_PAIRS` (Q3).
  - Remove the old single-palette contrast test.
- [X] T011 [US2] In `code/management/tests/unit/test_theme.py`:
  - Parametrize `test_default_and_custom_nodes_differ_in_fill_icon_and_label` over `dark` and `light`. Resolve `NODE_STYLES` fills per theme and assert that they differ, along with border style, icon and label.
  - Assert that `warning` and `danger` keep the icons `triangle-alert` and `circle-x` and the labels Unreachable and Invalid (FR-023; data-model.md Node style.Fill, Node style.Border style, Node style.Icon, Node style.Label).
- [X] T012 [P] [US2] Add failing tests to `code/management/tests/unit/test_theme_css.py`:
  - the `:where(:focus-visible)` rule with a 2 px solid `var(--focus)` outline, 2 px offset and `var(--r-6)` radius (FR-019);
  - the `@media (forced-colors: active)` block with `Highlight` outlines, `CanvasText` control borders and the selected-state outline (FR-021);
  - the `.radix-themes` mapping of surface, overlay, font and focus variables (FR-011);
  - the `.react-flow` mapping of background, edge, node and handle variables (FR-012).
- [X] T013 [P] [US2] Add failing browser tests to `code/management/tests/browser/test_theme.py`:
  - After a theme switch on the Community and Agent page, the computed `fill` of the background pattern, a node's background and border, and an edge's `stroke` equal the new theme's token values, with no reload (FR-012).
  - The profile dialog's content background equals `--surface` in the dark theme (FR-011).
  - Keyboard focus on the sign-in link, the Menu button, a graph node toggle and inside the profile dialog shows a 2 px outline in `--focus` with a 2 px offset (FR-019).
  - With `forced_colors="active"`, the focused control and the current sidebar link keep a non-`none` outline or border (FR-021).
  - At 767 px, Menu opens the sidebar in both themes (FR-024).
  - With the profile dialog open and `theme` set to `system`, changing the emulated OS preference keeps the dialog open and recolours it (Edge Cases, theme switch with an open dialog).
  - On the Test page, with a text test session running, clicking `theme-toggle` keeps the session, its transcript and its status (Edge Cases, theme switch during a running test call).

### Implementation for User Story 2

- [X] T014 [US2] In `code/management/management_app/theme.py`, replace the old `TEXT_PAIRS` and `GRAPHIC_PAIRS` with the `ContrastPair` dataclass, `SURFACES`, the canvas set and the full pair tuples from data-model.md Contrast pair. Adjust any token value only if a pair fails, and record the change in research.md R4. T010 passes.
- [X] T015 [US2] Convert `NODE_STYLES` in `code/management/management_app/theme.py` to the `var(--…)` values in data-model.md Node style (Node style.Fill, Node style.Border, Node style.Border style). In `code/management/management_app/state/configuration_editor.py`, change the edges:
  - custom community links to `var(--edge)`, solid;
  - fixed links to `var(--edge-soft)` with the `6 4` dash;
  - handovers to `var(--agent)`, and markers to match.

  Node, label and status colours use `theme.var(...)` (plan.md token mapping). T011 passes.
- [X] T016 [US2] In `code/management/management_app/components/configuration_graph.py`:
  - set the `Background` colour to `var(--grid-dot)`;
  - replace every literal colour with token references;
  - pass xyflow `colorMode` from Reflex's resolved colour mode instead of `"light"`;
  - drop the local 3 px focus rule in favour of the global ring (research.md R6).
- [X] T017 [US2] In `theme_css()` in `code/management/management_app/theme.py`, add the focus ring, the forced-colours block, the `.radix-themes` mapping and the `.react-flow` mapping (research.md R5, R6, R7). In `FRAME_CSS` in `code/management/management_app/components/frame.py`, delete the 3 px rule `.caller-frame :focus-visible, .caller-login a:focus-visible`, so the global ring applies. T012 and T013 pass.

**Checkpoint**: Both themes pass every contrast pair. Graphics and library components follow a switch without a reload.

---

## Phase 5: User Story 3 - Developers build later v2 pages from named tokens (Priority: P1)

**Goal**: Pages and components use only named tokens, and a guard test fails on any literal colour.

**Independent Test**: Adding `"#123456"` or `"rgba(0,0,0,.5)"` to any file under `management_app/pages/` or `management_app/components/` makes the unit tests fail with file and line.

### Tests for User Story 3

- [X] T018 [US3] Add the literal-colour guard (research.md R9) to `code/management/tests/unit/test_theme_css.py`. It scans every `.py` file in `code/management/management_app/pages/` and `code/management/management_app/components/` and reports file and line for each hex colour, `rgb(`, `rgba(`, `hsl(`, `hsla(`, or `white` or `black` used as a colour value. A self-test proves that it flags a sample and ignores `#main`-style anchors (FR-003, SC-002). It fails until T019 to T023 remove the literals.
- [X] T033 [P] [US3] Add failing browser tests to `code/management/tests/browser/test_theme.py` for both themes:
  - the sign-in link and `.caller-button-primary` have the `--btn` `linear-gradient` background image and white text (FR-022);
  - the computed border colour of an input and a select on the Community and Agent page, and of an input, a select and a textarea on the Settings page, equals the resolved `--control-line` (FR-016).

  It fails until T019 to T023 restyle the buttons and controls.

### Implementation for User Story 3

- [X] T019 [P] [US3] In `code/management/management_app/components/frame.py`, change colours only (plan.md token mapping):
  - `FRAME_CSS`, `FRAME_CODE` and inline styles use `theme.var(...)`;
  - `.caller-button-primary` and the sign-in link use `var(--btn)`, `var(--on-btn)` and `var(--btn-shadow)` (FR-022);
  - the active sidebar link uses `var(--active-bg)` with a 3 px `var(--tempo)` background layer and `var(--fg)`;
  - the sidebar uses `var(--nav-bg)` and `var(--line)`;
  - controls use `var(--control-line)` (FR-016);
  - notices use the `-ink` and `-soft` tokens;
  - `frame()` drops its inline page background, colour and font.

  Structure, copy, landmarks and test ids stay the same (FR-024).
- [X] T020 [P] [US3] In `code/management/management_app/components/profile.py` and `code/management/management_app/components/session_warning.py`, replace `COLORS` and literal colours with `theme.var(...)`; the segmented control shadow is `var(--seg-shadow)`.
- [X] T021 [P] [US3] In `code/management/management_app/pages/login.py`, `dashboard.py`, `settings.py` and `status.py`, replace `COLORS` and literal colours with `theme.var(...)` (plan.md token mapping).
- [ ] T022 [P] [US3] In `code/management/management_app/pages/community_agent.py`, `agents.py` and `communities.py`, replace `COLORS` and literal colours with `theme.var(...)`, using `var(--control-line)` for control borders and the `-ink` and `-soft` tokens for states.
- [ ] T023 [P] [US3] In `code/management/management_app/pages/test_console.py`, `tools.py` and `relationships.py`, replace literal colours with `theme.var(...)`; the voice and text channels use the `voice` and `text` families.
- [ ] T024 [US3] In `code/management/management_app/theme.py`, remove `COLORS`, `FONT_FAMILY` and `FOCUS_RING`, update the module docstring to describe the two-theme mechanism, and fix any remaining import. T018 and T033 pass, and `ci.py check` is clean.

**Checkpoint**: No literal colour remains outside `theme.py`, and later issues add tokens through the documented mechanism.

---

## Phase 6: User Story 4 - No motion for users who ask for none (Priority: P2)

**Goal**: With `prefers-reduced-motion: reduce`, no animation or transition runs, and the content is otherwise the same.

**Independent Test**: With Playwright `reduced_motion="reduce"`, `document.getAnimations()` is empty and computed transition durations are `0s` on every view, including one with a spinner.

### Tests for User Story 4

- [ ] T025 [P] [US4] Add a failing test to `code/management/tests/unit/test_theme_css.py`: `theme_css()` has a `@media (prefers-reduced-motion: reduce)` block that sets `animation: none !important`, `transition: none !important` and `scroll-behavior: auto !important` on `*`, `*::before` and `*::after` (FR-020).
- [ ] T026 [P] [US4] Add failing browser tests to `code/management/tests/browser/test_theme.py` with `reduced_motion="reduce"`:
  - on the dashboard, the configuration editor while loading (spinner, using `/_test/fault` to delay `/v2/configuration`), the Status page and the Test page, `document.getAnimations()` is empty and no element has a non-zero computed `transition-duration`;
  - the same `data-testid` elements are present as without the preference (FR-020, SC-005).

### Implementation for User Story 4

- [ ] T027 [US4] Add the reduced-motion block to `theme_css()` in `code/management/management_app/theme.py` (research.md R7). T025 and T026 pass.

**Checkpoint**: The reduced-motion preference stops every animation and transition.

---

## Phase 7: User Story 5 - Today's pages look v2 but keep their layout (Priority: P2)

**Goal**: Every existing view uses the v2 colours, fonts, radii and shadows, with unchanged structure, copy, landmarks and test ids.

**Independent Test**: The existing browser suites pass unchanged in the default theme, each view has the same test ids, landmarks and visible text in light and dark, and the new look checks pass in both themes.

### Tests for User Story 5

- [ ] T028 [P] [US5] Add browser tests to `code/management/tests/browser/test_theme.py` for both themes:
  - for each User Story 5 view, the set of `data-testid` values, the landmarks and the visible text are identical in light and dark (FR-024, SC-006);
  - `body` paints the glow over `--bg` (FR-025);
  - the computed `font-family` of `body` starts with "Segoe UI Variable Text" (FR-001);
  - no request goes to a non-local origin or to a font file on any view (FR-026, SC-008).

### Implementation for User Story 5

- [ ] T029 [US5] Run the existing suites `code/management/tests/browser/test_frame.py`, `test_shell.py`, `test_configuration_editor.py`, `test_test_page.py`, `test_status_page.py`, `test_settings_page.py` and `test_test_console_formatting.py`. Fix only colour or font assertions, and only in those files. Fix any layout, copy or test-id regression in the page or component that caused it, not in the test (FR-024, SC-006, in the default theme). T028 passes.

**Checkpoint**: Today's pages look v2 in both themes with their layout unchanged.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [ ] T030 [P] Update `docs/management-frontend.md` (FR-028, Principle III):
  - **Design Tokens**: the token groups and both themes, the mechanism for adding a token, the contrast rule and the fixed values, and a Mermaid diagram of theme resolution (plan.md Theme resolution).
  - **Graph Conventions**: token-driven node and edge colours, dashed soft and fixed edges, and `colorMode`.
  - **Frame and Session**: the theme button, storage in this browser only, and that sign-out keeps the choice.
- [ ] T031 [P] Update `docs/testing.md`: add `test_theme.py` to the management browser suites table, and describe the two-theme contrast and literal-colour guard unit tests.
- [ ] T032 Run `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `uv run --project code/tools --locked python code/tools/scripts/ci.py test`, then follow the manual checks in `specs/117-design-tokens-theme/quickstart.md`. Fix any finding in the file that caused it.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none.
- **Foundational (Phase 2)**: blocks every story. T001 and T002 come before T003 and T004; T005 depends on T004.
- **US1 (Phase 3)**: depends on Phase 2.
- **US2 (Phase 4)**: depends on Phase 2. T007 covers focus on the theme button. T013's Test-page check clicks `theme-toggle` (T008), so run Phase 4 after US1.
- **US3 (Phase 5)**: depends on Phase 2 and on T015 and T016, which already remove the literal colours from the editor state and the graph. T018 and T033 come before T019 to T023, and T024 depends on T019 to T023.
- **US4 (Phase 6)**: depends on Phase 2 only.
- **US5 (Phase 7)**: depends on US3, whose page restyle it checks.
- **Polish (Phase 8)**: depends on every story.

### User Story Dependencies

```mermaid
flowchart LR
    F[Phase 2 Foundational] --> US1[US1 Theme and toggle]
    F --> US2[US2 Contrast and graphics]
    F --> US4[US4 Reduced motion]
    US1 --> US2
    US2 --> US3[US3 Named tokens only]
    US3 --> US5[US5 Look v2, keep layout]
    US1 --> P[Phase 8 Polish]
    US4 --> P
    US5 --> P
```

### Within Each User Story

- Tests are written first and fail before implementation.
- `theme.py` changes come before the files that use them.
- Commit each task on its own, with the task ticked `[X]` in this file.

## Parallel Opportunities

- Phase 2: T001 and T002.
- US1: T006 and T007.
- US2: T012 and T013, while T010 and T011 run in sequence in the same file.
- US3: T018 and T033, then T019 to T023, which touch different files.
- US4: T025 and T026.
- US4 can run alongside US1 to US3 once Phase 2 is done.
- Polish: T030 and T031.

### Parallel Example: User Story 3

```text
Task: "T019 [US3] Restyle colours in code/management/management_app/components/frame.py"
Task: "T020 [US3] Restyle colours in components/profile.py and components/session_warning.py"
Task: "T021 [US3] Restyle colours in pages/login.py, dashboard.py, settings.py, status.py"
Task: "T022 [US3] Restyle colours in pages/community_agent.py, agents.py, communities.py"
Task: "T023 [US3] Restyle colours in pages/test_console.py, tools.py, relationships.py"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 2: the tokens and pre-paint CSS.
2. Phase 3: theme resolution, the toggle and persistence.
3. Stop and validate: the console follows the OS and remembers the toggle.

### Incremental Delivery

Each implement session takes one phase (at most 10 tasks):

1. Phase 2.
2. US1.
3. US2.
4. US3.
5. US4.
6. US5.
7. Polish.

Every phase leaves the suites green and is pushed before the next starts.
