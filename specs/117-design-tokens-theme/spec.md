# Feature Specification: Console v2 · Design tokens and light/dark theme

**Feature Branch**: `copilot/feature-console-v2-tokens-theme`

**Created**: 2026-12-11

**Issue**: #117

**Status**: Draft

**Input**: User description: "Issue #117: [Feature]: Console v2 · Design tokens and light/dark theme"

## Context

The management console has a single light palette and one font, defined as a
small set of named colours. It has no dark theme, no radius, spacing or type
scale, and several pages and components still contain literal colours. The
Allegro Console v2 design (parent issue #176) defines a token set for a dark and
a light theme, plus fonts, layout sizes, gradients, a focus ring and motion
rules. Every later v2 issue (#123, #124, #127, #128, #136, #168) builds on these
tokens, so this feature ships first.

The design's values are reproduced in **Design token reference** below. Some of
them fail WCAG 2.1 AA; this feature changes those values before anything else
uses them.

## Clarifications

### Session 2026-12-11

- Q: Should today's pages keep their current layout and take on only the v2 colours, fonts, radii and shadows, with the screenshots read as the token look only and the theme button placed left of **User Profile** in today's top bar? → A: Yes (A). Only colours, fonts, radii and shadows change. `--nav-w`, `--top-h` and the breakpoints are defined as tokens, but today's sidebar and top bar keep their sizes until #127 applies them. The toggle sits left of **User Profile**. (@marvinbuss, PR comment 7619256737)
- Q: When the browser has no stored theme choice, should the console follow the operating-system preference (light when the system doesn't say), or always start dark as the prototype does? → A: Follow the operating system; use light when the system reports no dark preference (A). (@marvinbuss, PR comment 7619256737)
- Q: Should control borders and graph node outlines get their own tokens that reach 3:1, while `--line`, `--line-soft` and `--line-strong` keep the design's subtle values for decorative dividers? → A: Yes (A). Add control-border tokens that reach 3:1 and raise `--node-line` to 3:1; `--line`, `--line-soft` and `--line-strong` stay decorative at the design's values. (@marvinbuss, PR comment 7619256737)
- Q: Should this feature build the prototype's `?theme=` link parameter? → A: No, don't build it (A). (@marvinbuss, PR comment 7619256737)
- Q: Should the Login and **No access** views also offer the theme button? → A: No button there; they use the stored choice or the operating system (A). (@marvinbuss, PR comment 7619256737)
- Q: How should SC-006 ("the existing browser tests … pass in both themes") be verified, when each existing suite opens its own browser context without a colour scheme? → A: The existing suites pass unchanged in the default theme, and a new browser test proves that every User Story 5 view has the same `data-testid` values, landmarks and visible text in light and dark (A). (@marvinbuss, PR comment 7622620063)
- Q: How should the edge case "browser storage unavailable (blocked or private mode)" be handled, given that Reflex itself needs browser storage to start? → A: A private window keeps the choice for that window and follows the operating system in a new one. Storage that the browser blocks outright is out of scope (A). (@marvinbuss, PR comment 7622620063)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The console opens in my preferred theme and remembers my choice (Priority: P1)

An editor who works for hours in the console switches to the dark theme from the
top bar. The page changes at once, without a reload, and keeps the dark theme
the next time they open the console in the same browser, also after signing
out and in again. A tester whose operating system is set to light opens the
console for the first time and sees the light theme without doing anything.

**Why this priority**: The theme choice is the visible outcome of the feature
and the base that every later v2 page relies on.

**Independent Test**: In a browser with no stored choice, open the console with
the operating system set to light, then to dark, and check the rendered theme.
Switch the theme with the top-bar button by mouse and by keyboard, reload, open
a new tab, sign out and in, and check that the chosen theme stays.

**Acceptance Scenarios**:

1. **Given** no stored choice and an operating-system preference for light (or
   dark), **When** the console or the login page loads, **Then** it renders in
   that theme.
2. **Given** the dark theme, **When** the top bar renders, **Then** the theme
   button shows a sun icon and is named "Switch to light theme"; in the light
   theme it shows a moon icon and is named "Switch to dark theme".
3. **Given** the theme button has keyboard focus, **When** the user presses
   Enter or Space or clicks it, **Then** the theme switches at once without a
   reload, focus stays on the button, and its icon and name update.
4. **Given** the user chose a theme, **When** they reload, open a new tab, or
   sign out and in again in the same browser, **Then** the same theme is used.
5. **Given** a stored theme, **When** any view loads (including Login,
   **No access** and **Role required**), **Then** the first paint is already in
   that theme, with no flash of the other theme.
6. **Given** a theme switch, **When** a dialog, button, spinner or select is on
   screen, **Then** it follows the new theme; no light dialog appears in the
   dark theme.
7. **Given** a theme switch, **When** the page contains drawn graphics (the
   configuration graph's dot grid, nodes and edges; any vector or canvas
   drawing), **Then** they redraw in the new theme's colours without a reload.

---

### User Story 2 - Everything is readable in both themes (Priority: P1)

A low-vision operator can read every text, chip and badge, and can see every
control border, chart line and focus outline, in the dark and in the light
theme. Keyboard focus is always visible.

**Why this priority**: WCAG 2.1 AA (1.4.3, 1.4.11, 2.4.7) is a project
constraint, and several of the design's values fail it today.

**Independent Test**: An automated contrast check measures every text pair and
every graphic pair of both themes, blending translucent colours over the
surface they sit on. A keyboard pass over each view checks the focus outline.

**Acceptance Scenarios**:

1. **Given** either theme, **When** the contrast check runs, **Then** every text
   pair measures at least 4.5:1 and every graphic pair at least 3:1.
2. **Given** either theme, **When** any interactive element receives keyboard
   focus (including the sign-in link, the Menu button, graph node toggles and
   dialogs), **Then** it shows a 2 px solid outline in the focus colour with a
   2 px offset and 6 px corner radius.
3. **Given** a border that is the only cue identifying a control (input, select
   trigger, search button, stepper, segmented control), **When** the contrast
   check runs, **Then** it measures at least 3:1 against the surface it sits on.
4. **Given** the light theme, **When** a chip or badge shows text on its soft
   fill, **Then** the text measures at least 4.5:1.
5. **Given** either theme, **When** native controls and scrollbars render,
   **Then** they match the theme.
6. **Given** a width below 768 px, **When** the Menu button opens the sidebar,
   **Then** it works and meets contrast in both themes.

---

### User Story 3 - Developers build later v2 pages from named tokens (Priority: P1)

A developer of a later v2 issue uses a named token for every colour, gradient,
shadow, radius, font and layout size, and adds new tokens through the same
mechanism. The contrast check protects the tokens, and a check fails when a page
or component contains a literal colour.

**Why this priority**: Issues #123, #124, #127 and #128 are blocked on this
token set; without the guard, literal colours creep back in.

**Independent Test**: The automated checks fail when a literal colour is added
to a page or component, or when a token pair falls below its contrast minimum,
and pass on the delivered code.

**Acceptance Scenarios**:

1. **Given** any page or component, **When** it renders, **Then** every colour,
   gradient, shadow, font and radius comes from a named token, and no page or
   component file contains a literal colour. Layout-size tokens exist but are
   applied by #127.
2. **Given** any primary action (today the primary button style and the sign-in
   link), **When** it renders, **Then** it uses the primary-button gradient with
   white text, which measures at least 4.5:1 on each gradient stop.
3. **Given** the configuration graph in either theme, **When** default and
   custom communities and agents render, **Then** they still differ in fill,
   border style (dashed or solid), icon and label, and the Unreachable and
   Invalid states keep their icon and label.

---

### User Story 4 - No motion for users who ask for none (Priority: P2)

A user who set "reduce motion" in their operating system sees no pulsing,
waving or sliding. A user of Windows high-contrast (forced colours) mode still
sees focus outlines, control borders and selected states.

**Why this priority**: These are accessibility preferences that the design
covers, but they affect fewer users than theme and contrast.

**Independent Test**: Load each view with the reduced-motion preference and
check that no animation or transition runs; load it in forced-colours mode and
check that focus, borders and selection stay visible.

**Acceptance Scenarios**:

1. **Given** the reduced-motion preference, **When** any view renders, **Then**
   no animation or transition runs (live ping, waves, typing dots, toasts, node
   fades), and the content is otherwise the same.
2. **Given** forced-colours mode, **When** any view renders, **Then** focus
   outlines, control borders and selected states stay visible.

---

### User Story 5 - Today's pages look v2 but keep their layout (Priority: P2)

Every existing view takes on the v2 colours, fonts, radii and shadows in both
themes without moving anything. Later v2 issues change the layout.

**Why this priority**: The restyle proves the tokens on real pages, while the
layout work belongs to #127, #123, #124, #128 and #136.

**Independent Test**: The existing browser tests for the frame, shell,
configuration editor, Test, Status and Settings pages keep passing in the
default theme, apart from assertions about specific colours, and each view has
the same test identifiers, landmarks and visible text in light and dark.

**Acceptance Scenarios**:

1. **Given** the Login, No access, Role required, Dashboard, Community and
   Agent, Test, Status and Settings views, the session warning, the "test
   left" notice and the loading and error wrapper, **When** they render in
   either theme, **Then** their structure, element order, copy, landmarks,
   test identifiers and layout sizes are unchanged; only colours, fonts, radii
   and shadows change. The only added element is the theme button in the
   signed-in top bar.

---

### Edge Cases

- **Private browser window**: the choice persists for that window only. A new
  private window has no stored choice and follows the operating-system
  preference. Browsers that block site storage outright are out of scope (see
  Assumptions).
- **Stored value is missing, unknown or corrupt**: it is ignored, and the
  console follows the operating-system preference.
- **Operating system preference changes while the console is open** and no
  choice is stored: the console follows the new preference.
- **Operating system reports no preference**: the console uses the light
  theme.
- **A `?theme=` link parameter is present**: it has no effect; the stored
  choice or the operating-system preference decides the theme.
- **Several tabs are open** and the user switches in one: other tabs use the
  new theme the next time they load.
- **The Segoe UI Variable fonts are not installed** (non-Windows systems): the
  listed system fallbacks are used; no web fonts are downloaded.
- **Theme switch during a running test call or an open dialog**: the call and
  the dialog continue; only their colours change.

## Requirements *(mandatory)*

### Functional Requirements

**Tokens**

- **FR-001**: The console MUST define every token in **Design token reference**
  for both the dark and the light theme, plus the global tokens and the radius,
  type, spacing and breakpoint scales, under the names listed there.
- **FR-002**: The literal design colours listed in **Design token reference**
  (scrim, shadows, avatar and microphone gradients, live-ping and
  microphone-pulse glows, segmented-control shadow, brand glyph) MUST become
  named tokens.
- **FR-003**: Every colour, gradient, shadow, font and radius used by a page or
  component MUST come from a named token; no page or component file may contain
  a literal colour, and an automated check MUST enforce this. The layout-size
  tokens (`--nav-w`, `--top-h`, breakpoints) are defined in this feature, but
  today's sidebar and top bar keep their current sizes until #127 applies
  them.
- **FR-004**: Later features MUST be able to add tokens for both themes through
  the same mechanism, and the contrast check MUST cover tokens they add to its
  pair lists.

**Theme resolution and toggle**

- **FR-005**: On load, the console MUST use the stored theme choice if one
  exists; otherwise it MUST follow the operating-system preference, and use
  the light theme when the operating system reports no dark preference.
- **FR-006**: The signed-in top bar MUST show a theme button at every width,
  placed left of **User Profile** until #127 moves it. It is a 34 px ghost icon
  button with an 18 px icon: a sun named "Switch to light theme" in the dark
  theme, a moon named "Switch to dark theme" in the light theme. The Login and
  **No access** views show no theme button; they use the stored choice or the
  operating-system preference.
- **FR-007**: Activating the theme button by click, Enter or Space MUST switch
  the theme at once without a reload, keep focus on the button, and update its
  icon and accessible name.
- **FR-008**: The console MUST store the chosen theme only in the user's
  browser, so it survives reloads, new tabs and signing out and in. The choice
  MUST NOT be sent to the server, logged, or included in telemetry.
- **FR-009**: Every view, including Login, **No access**, **Role required** and
  the loading view, MUST paint its first frame in the resolved theme, with no
  flash of the other theme.
- **FR-010**: Native controls and scrollbars MUST match the active theme.
- **FR-011**: Dialogs, buttons, spinners, selects and other library components
  MUST follow the active theme, including after a switch without a reload.
- **FR-012**: Drawn graphics (the configuration graph's dot grid, nodes and
  edges, and any vector or canvas drawing) MUST use theme colours and redraw in
  the new theme's colours after a switch without a reload.
- **FR-013**: The console MUST NOT take the theme from the link: the
  prototype's `?theme=` parameter is not built, has no effect on the rendered
  theme, and never changes the stored choice.

**Accessibility**

- **FR-014**: In both themes, every text pair MUST measure at least 4.5:1 and
  every graphic pair (control borders, chart lines, graph edges, icons that
  carry meaning, focus outline) at least 3:1. Translucent tokens MUST be blended
  over the surface they sit on before measuring.
- **FR-015**: The design values that fail FR-014 MUST be changed so that these
  pairs reach at least 3:1: dark edge on surface-2 and surface-3; light edge;
  soft edge in both themes; light warn graphics on the page background and on a
  surface-3 track; light ok graphics on surface-3.
- **FR-016**: A border that is the only cue identifying a control (input, select
  trigger, search button, stepper, segmented control) MUST use a dedicated
  control-border token (for example `--control-line`), defined for both themes,
  that measures at least 3:1 against every surface a control sits on. The graph
  node outline `--node-line` MUST be raised to at least 3:1 against the canvas
  and the surfaces nodes sit on. `--line`, `--line-soft` and `--line-strong`
  keep the design's values, are decorative only (dividers, card edges), and
  MUST NOT be the only cue that identifies a control.
- **FR-017**: Light chip and badge text on its soft fill MUST measure at least
  4.5:1, including warn-ink on warn-soft, ok-ink on ok-soft (the sidebar's
  percentage badge) and the environment tag.
- **FR-018**: Subtle text on surface-3 (both themes) and light warn-ink or
  ok-ink on surface-3 MUST be fixed to at least 4.5:1, or recorded as banned
  pairs that no view uses.
- **FR-019**: Every interactive element MUST show, on keyboard focus, a 2 px
  solid outline in the focus colour with a 2 px offset and 6 px corner radius,
  in both themes.
- **FR-020**: With the reduced-motion preference, no animation or transition
  may run on any view; the content stays otherwise the same.
- **FR-021**: In forced-colours mode, focus outlines, control borders and
  selected states MUST stay visible.
- **FR-022**: Primary actions MUST use the primary-button gradient with white
  text; the brand green `#197767` is retired.
- **FR-023**: Default and custom graph nodes MUST keep differing in fill, border
  style, icon and label in both themes, and the Unreachable and Invalid states
  MUST keep their icon and label.

**Restyle**

- **FR-024**: Every existing view and component listed in User Story 5 MUST use
  the tokens in both themes, with its structure, element order, copy,
  landmarks, test identifiers and layout sizes unchanged. The screenshots in
  the issue show the token look only; their layout belongs to later issues.
- **FR-025**: The page background MUST paint the theme's glow over the
  background colour, fixed to the viewport.
- **FR-026**: Only system fonts may be used; the console MUST NOT request web
  fonts or any third-party resource.

**Tests and documentation**

- **FR-027**: Automated tests MUST cover the contrast of both themes, the
  literal-colour guard, and, in a real browser, the toggle (mouse and keyboard),
  persistence across reload, the operating-system default, first paint
  without a flash, reduced motion and the focus outline.
- **FR-028**: The maintained documentation MUST describe the design tokens, the
  theme resolution (with a Mermaid diagram), the graph conventions, the frame
  and session behaviour, and the tests.

### Key Entities

- **Theme**: `dark` or `light`. Resolved from the stored choice, then the
  operating-system preference. Lives only in the browser.
- **Design token**: a named value (colour, gradient, shadow, font, size,
  radius) with one value per theme, or one global value.
- **Contrast pair**: a foreground token, a background token, the kind (text or
  graphic) and its minimum ratio, measured in each theme. Decorative lines
  (`--line`, `--line-soft`, `--line-strong`) are not graphic pairs, because they
  never identify a control on their own.

## Design token reference

The values below are the design's. Values that fail FR-014 change in this
feature; the changed values are recorded in the plan and the documentation.

**Global tokens (both themes)**

| Token | Value |
| --- | --- |
| `--font` | "Segoe UI Variable Text", "Segoe UI", "Liberation Sans", Arial, system-ui, sans-serif |
| `--font-d` (headings) | "Segoe UI Variable Display", then the same fallbacks |
| `--mono` (ids, prompts, timings) | "Cascadia Code", "Cascadia Mono", Consolas, "Liberation Mono", "DejaVu Sans Mono", monospace |
| `--nav-w` / `--top-h` | 236 px (64 px at ≤1180 px) / 56 px |
| `--tempo` | `linear-gradient(90deg, #8B5CF6 0%, #3B82F6 55%, #22D3EE 100%)` |
| `--btn` (primary buttons) | `linear-gradient(135deg, #7C3AED 0%, #2563EB 55%, #0E7490 100%)` |
| `--bot` (agent avatar) | `linear-gradient(135deg, #7C3AED, #0E7490)` |

**Theme tokens (dark | light)**

| Group | Token | Dark | Light |
| --- | --- | --- | --- |
| Surfaces | `--bg`, `--nav-bg` | #0A0F22, #0C1229 | #F4F6FB, #FBFCFE |
| | `--top-bg` (with 12 px blur) | rgba(10,15,34,.82) | rgba(250,251,254,.86) |
| | `--surface`, `--surface-2`, `--surface-3` | #111833, #161F3E, #1F2A50 | #FFFFFF, #F6F8FC, #E8ECF5 |
| | `--glass`, `--code-bg` | rgba(17,24,51,.72), #0D1430 | rgba(255,255,255,.8), #F8F9FD |
| States | `--hover`, `--active-bg` | rgba(148,163,214,.07), .12 | rgba(30,41,82,.05), .075 |
| | `--sel-bg`, `--chip-bg` | rgba(34,211,238,.07), rgba(148,163,214,.08) | rgba(8,145,178,.06), rgba(30,41,82,.05) |
| Lines | `--line`, `--line-soft`, `--line-strong` | #222D55, #1A2347, #34437B | #DFE4EF, #EBEEF5, #C3CBDF |
| Text | `--fg`, `--fg-2`, `--fg-muted`, `--fg-subtle` | #EEF1FA, #C9D0E6, #A3AECD, #808CB3 | #0E132D, #28324F, #4A5576, #5F6B8F |
| Voice | base, `-ink`, `-soft`, `-line`, `-ghost` | #22D3EE, #67E8F9, α .13, .38, .05 of base | #0891B2, #0E7490, α .10, .36, .04 |
| Text channel | same five | #A78BFA, #C4B5FD, α .15, .40, .05 | #7C3AED, #6D28D9, α .09, .32, .035 |
| Agent | same five | #34D399, #6EE7B7, α .13, .38, .05 | #059669, #047857, α .10, .34, .04 |
| Tool | base, `-ink`, `-soft` | #60A5FA, #93C5FD, α .14 | #2563EB, #1D4ED8, α .09 |
| Warn | five | #FBBF24, #FCD34D, α .13, .48, .05 | #D97706, #B45309, α .10, .46, .045 |
| Danger | base, `-ink`, `-soft`, `-line` | #F87171, #FCA5A5, α .14, .42 | #DC2626, #B91C1C, α .09, .38 |
| Ok | base, `-ink`, `-soft`, `-line` | #4ADE80, #86EFAC, α .12, .38 | #16A34A, #15803D, α .10, .36 |
| Focus | `--focus` | #7DD3FC | #0891B2 |
| Depth | `--shadow` | inset 0 1px 0 rgba(255,255,255,.03), 0 10px 30px rgba(2,6,23,.32) | 0 1px 2px rgba(16,24,40,.05), 0 6px 18px rgba(16,24,40,.06) |
| Canvas | `--canvas-bg`, `--grid-dot` | #0B1126, rgba(148,163,214,.17) | #F7F9FD, rgba(30,41,82,.14) |
| | `--grp-bg`, `--grp-def` | rgba(22,31,62,.78), rgba(30,42,80,.42) | rgba(255,255,255,.9), rgba(232,236,245,.65) |
| | `--node-bg`, `--node-line`, `--node-shadow` | #18223F, #2E3B6B, 0 6px 16px rgba(2,6,23,.45) | #FFFFFF, #D2D9E9, 0 4px 12px rgba(16,24,40,.08) |
| | `--edge`, `--edge-soft` | #55659A, #3F4D80 | #93A0C0, #B5BED4 |
| Chat | `--bubble`, `--bubble-voice`, `--bubble-text` | #151E3B, rgba(34,211,238,.10), rgba(167,139,250,.12) | #F2F4FA, rgba(8,145,178,.08), rgba(124,58,237,.07) |

"α .13" means the base colour at that opacity.

**Added by this feature** (Clarifications, Q3): a control-border token (for
example `--control-line`) for both themes, measuring at least 3:1 on every
surface a control sits on. `--node-line` is raised to at least 3:1. The line
tokens above stay decorative at the design's values.

**Background glow** (`--glow`, painted over `--bg` and fixed to the viewport):
dark `radial-gradient(900px 520px at 14% -10%, rgba(34,211,238,.10), transparent 62%), radial-gradient(820px 560px at 104% 108%, rgba(139,92,246,.14), transparent 62%)`;
light uses violet at .08.

**Literal design colours that become tokens**: overlay scrim
rgba(2,6,23,.55) and dialog shadow 0 30px 80px of the same colour;
primary-button shadow rgba(37,99,235,.28) and brand-mark shadow
rgba(59,130,246,.32); avatar gradient #475569→#1E293B and microphone gradient
#0E7490→#0891B2; live-ping rgba(74,222,128,.55) and microphone-pulse
rgba(34,211,238,.55); segmented-control shadow rgba(0,0,0,.2); brand glyph
#FFFFFF and #3D4BD6. Toasts invert `--fg` and `--bg`.

**Scales**

- Radius: 5, 6 (focus ring, tag), 7, 8 (input), 9 (button), 10 (list row), 12,
  14 (card), 99 (pill).
- Type: 10.5 to 15 px in half steps, plus 17, 18, 24 (page title, weight 650),
  30 and 54 (tabular numbers). Weights 400, 600, 650 and 700. Body 14 px with
  1.45 line height.
- Spacing: 2 to 24 px.
- Breakpoints: 1180 px (icon rail) and 768 px (Menu).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of text pairs measure at least 4.5:1 and 100% of graphic
  pairs at least 3:1, in both themes, in the automated contrast check.
- **SC-002**: 0 literal colours remain in page and component files, as reported
  by the automated guard.
- **SC-003**: A first-time visitor sees the theme that matches their operating
  system on 100% of views, and a returning visitor sees their stored theme on
  the first paint of 100% of views, with no flash of the other theme.
- **SC-004**: Switching the theme takes one action (click, Enter or Space),
  needs no reload, and keeps keyboard focus on the button.
- **SC-005**: With the reduced-motion preference, 0 animations or transitions
  run on any view.
- **SC-006**: The existing browser tests for the frame, shell, configuration
  editor, Test, Status and Settings pages pass in the default theme with no
  change other than colour assertions, and every User Story 5 view has the same
  `data-testid` values, landmarks and visible text in light and dark.
- **SC-007**: 0 requests carry the theme choice to the server, and 0 log or
  telemetry events contain it.
- **SC-008**: 0 web-font or third-party requests are made by any view.

## Assumptions

- The theme button lives in the signed-in top bar. The Login and **No access**
  views have no top bar today, so they follow the stored choice or the
  operating system but offer no toggle (Clarifications, Q5); #127 (App shell
  v2) decides the final position.
- Once a user chooses a theme, there is no way back to "follow the operating
  system" in this feature; #168 adds "Match system" to the account menu.
- Layout sizes (`--nav-w`, `--top-h`, breakpoints) are defined as tokens now;
  today's layout keeps its current sizes until #127 applies them, because this
  feature must not change the layout.
- Buttons, chips, form controls, cards, tables, icons, charts and the v2 graph
  look are restyled by #123, #124, #128 and #136; this feature recolours what
  exists today without redesigning it.
- The Segoe UI Variable fonts exist only on Windows; other systems show the
  listed fallbacks, which is acceptable.
- The focus outline narrows from today's 3 px to 2 px; the design's ratios
  (9.7–11.4:1 dark, 3.1–3.7:1 light) meet the 3:1 minimum.
- No server-side data, contract or infrastructure changes are needed.
- Browsers that block site storage outright are out of scope. Reflex reads
  `sessionStorage` and `localStorage` without a guard to connect and to apply
  its colour mode, so the console can't start there whatever the theme
  (Clarifications, analyze Q4).
