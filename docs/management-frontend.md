# Management Frontend

The management app is a Reflex single-page app behind one authenticated frame: a top bar, a sidebar
and the page content. This page describes its pages, roles, shared conventions and where its state
lives. Configuration tasks are in the [configuration guide](configuration-guide.md); the runtime
calls behind the Status and Settings pages are in [conversation endpoints](conversation-endpoints.md).

## Pages, Routes and Roles

| Page | Route | Editor | Tester | Purpose |
|------|-------|--------|--------|---------|
| Login | `/login` | yes | yes | Logo and one **Sign in** button; shows retry and session-ended messages |
| Dashboard | `/` | yes | yes | Welcome text and one card per page the user may open |
| Community and Agent | `/communities` | yes | no | Community and agent graph, settings panels, Tools section |
| Test | `/test` | with tester | yes, when tester-only tests are enabled | Text and voice test console |
| Status | `/status` | yes | yes | Foundry service, model deployments, reachability and check times |
| Settings | `/settings` | yes | no | Voice, reply length limit and idle timeout, plus read-only service values |

The editor role is `Configuration.Manager`; the tester role is the configured test role. The Test
page needs both roles unless the reviewed `TESTER_ONLY_TESTS` switch is on. A user with neither
role sees **No access** and a sign-out button; a page outside the user's roles shows **Role
required**. The server checks the same roles on every data call, so the sidebar is a convenience,
not the boundary. The old `/configuration` routes redirect to `/communities`, and
`/configuration/test` redirects to `/test`.

```mermaid
flowchart LR
    Anonymous[No session] --> Login["/login"]
    Login -->|Sign in, returnTo| Provider[Identity provider]
    Provider -->|callback| Return[Requested page or Dashboard]
    Return --> Dashboard["/ Dashboard"]
    Dashboard --> Communities["/communities"]
    Dashboard --> Test["/test"]
    Dashboard --> Status["/status"]
    Dashboard --> Settings["/settings"]
    Communities -. sidebar .-> Status
    Test -. sidebar .-> Settings
```

## Frame and Session

- The frame asks `GET /auth/session?page=<id>` before it renders, which also records `ui.page_view`.
  Without a session every route shows the login view; the sign-in link carries `returnTo` with
  the current page, and only exact page routes are accepted as return targets.
- The top bar holds the mark and the product name **Allegro**, linking to the dashboard. The login
  page shows the full logo with the "Allegro" wordmark, named "Allegro" for screen readers; the
  top-bar mark is decorative. Both are inline SVG in `components/brand.py` whose colours are
  tokens (`btn` tile, `glyph` and `glyph-2` artwork, `fg` and `text-ink` wordmark), so they
  follow the theme without a reload. The top bar also holds
  **User Profile** (name, account and roles, read-only), **User Settings** ("Coming soon") and
  **Sign out**. Sign-out ends the server session and clears the tab's session storage.
- The theme button, left of **User Profile**, switches between the light and the dark theme at
  once, without a reload, and keeps focus. In the dark theme it shows a sun and is named "Switch
  to light theme"; in the light theme, a moon and "Switch to dark theme". The choice is stored
  only in this browser (`localStorage["theme"]`) and is never sent to the server. New tabs use
  the stored choice on load; other open tabs keep their current theme until they reload. Sign-out
  clears only session storage, so the choice survives signing out and in again. Without a stored
  choice the console follows the operating system (see
  [Design Tokens](#design-tokens)). Login, **No access** and **Role required** show no theme
  button; they use the stored choice, else the operating system.
- Every page title ends with `| Allegro` (for example `Status | Allegro`).
- Five minutes before the session ends a warning offers **Stay signed in**. It extends the
  session while the sign-in token allows; when the token itself is about to end, it signs in
  again and returns to the same page. Open drafts live in the server-side state of this tab,
  which is bound to the signed-in user, so they come back for that user only. When the session
  has ended, the tab's state is dropped and the login page says unpublished changes were
  discarded.
- Leaving the Test page during a running test stops it like an explicit stop; the next page
  shows a notice.
- Below 768 px the sidebar collapses behind a **Menu** button. Every interactive element has a
visible focus outline: 2 px `--focus`, 2 px offset, 6 px radius.

## Components

Import display factories from `management_app.components`. The page owns the data, permissions,
selection and event handlers. Components render supplied values and children; they do not fetch
data or persist state. Pass untrusted strings as text, never as markup.

- Use `page_container` (or its flush variant) and one `page_header` (`h1`, regular or compact).
  Keep inline items and actions outside the heading. A `card` takes body children and optional
  icon tile, title (`h2`), subtext and right-hand action. At 1180 px and below `card_grid`
  reduces four columns to two and other multi-column layouts to one.
- `kpi_card` accepts a sparkline child. In `KpiDelta` specify direction and judgement separately:
  decreasing latency can mean “down 0.2 s, better”. The card shows the judgement as text, so
  it stays readable without colour. Use `large_number`, `section_label` and `separator` for
  standalone values, labels and rules.
- `tile_group` wraps persona, estimate, key-value and metric tiles. Pair a `meter` with its
  visible value or missing-data text. Its segments and optional target are decorative.
- `row_group` is a list. Use `list_row` for information and an optional right slot, `check_row`
  for a named status, and `selectable_row` for a separately tabbable button with `aria-pressed`.
  Use `new_row` for creation. Do not nest actions inside buttons. `facts` is a definition list;
  values can include chips and Copy buttons.
- Use `icon` and `icon_tile` with design names, not supplied SVG or URLs. Icons are decorative:
  name the containing control when it has no text. Use `fallback_icon` only for missing drawings.

### Tables and selection

Give `data_table` a name, `TableColumn` headers and `TableRow` values in column order. Mark
numeric columns for end alignment and allow wrapping where needed. Wide tables scroll locally.
Without `on_select` this is a native table; the empty message spans all columns.

With `on_select` it is a single-select grid. Supply stable, unique row keys, no interactive
cells, and the selected key. The owner updates selection on activation and clears it if that
row disappears. Focus stays in the browser, independent of selection.

| Key | Result |
| --- | --- |
| Tab or Shift+Tab | Enter at the selected row or the first row; leave on the next Tab or Shift+Tab. |
| Up / Down / Home / End | Move focus without wrapping or selecting. |
| Enter / Space | Request selection once by key, like a row click. The selected row exposes `aria-selected`. |

### Time and events

Pass an offset-bearing ISO instant to `time_display`. The initial `–` stays for missing or
invalid values. After hydration the browser uses its local zone, 24-hour time (`minute` or
`second`), short `date` (year only outside the current local year) and short `zone` (otherwise
the UTC offset at that instant). Status uses `stamp` for every timestamp, for example
`11 Nov, 11:00:00 CET`. Supply `timeline` events in reading order; mark elapsed labels such
as `+3:12` as relative so they are not converted. `audit_log` names a list of timed sentences.

### Data areas

Inside the session gate, use `components.frame.page_content` with `loading`, `error`, `on_retry`
and `content`. Content stays mounted. Each area has its own 1-second delay; `card_sized=True`
uses the smaller indicator. The owner clears stale errors on retry and maps failures to reviewed
plain text, never exception details, identifiers or response bodies. Use `empty_state` for a
successful empty result (optionally with an action) and `inline_notice` for persistent information,
warnings or danger, not a live failure alert.

```mermaid
flowchart LR
    Load[Owner starts load] --> Pending[Pending without indicator]
    Pending -->|Still pending at 1 s| Loading[Loading status]
    Pending -->|Early result cancels timer| Result{Outcome}
    Loading --> Result
    Result -->|Success| Data[Content or empty state]
    Result -->|Failure| Error[Safe alert with Retry]
    Error -->|Retry this area only| Load
```

## Design Tokens

The console has a dark and a light theme. Every colour, gradient, shadow, font, radius, spacing
and layout size is a named token in `management_app/theme.py`. `theme_css()` writes the tokens as
CSS custom properties into the stylesheet in the head of every route, the login page included.
Pages and components use `theme.var("<name>")`, which returns `var(--<name>)` and raises
`KeyError` for an unknown name. A unit test fails if any page or component file contains a literal
colour, so a theme switch restyles every page at once.

| Group | Tokens | Value |
|-------|--------|-------|
| Surfaces | `bg`, `nav-bg`, `top-bg`, `surface`, `surface-2`, `surface-3`, `glass`, `code-bg`, `glow`, `hover`, `active-bg`, `sel-bg`, `chip-bg` | per theme |
| Lines | `line`, `line-soft`, `line-strong` (decorative dividers); `control-line` (the border of inputs, selects and other controls) | per theme |
| Text | `fg`, `fg-2`, `fg-muted`, `fg-subtle`, `toast-bg`, `toast-fg` | per theme |
| Colour families | `voice`, `text`, `agent`, `tool`, `warn`, `danger`, `ok`, each with `-ink` for text and `-soft` for fills; most also have `-line` and `-ghost` | per theme |
| Focus and depth | `focus`, `shadow` | per theme |
| Graph and chat | `canvas-bg`, `grid-dot`, `grp-bg`, `grp-def`, `node-bg`, `node-shadow`, `node-line`, `edge`, `edge-soft`, `bubble`, `bubble-voice`, `bubble-text` | per theme |
| Gradients and effects | `tempo`, `btn`, `bot`, `avatar`, `mic`, `on-btn`, `glyph`, `glyph-2`, `scrim`, `dialog-shadow`, `btn-shadow`, `mark-shadow`, `seg-shadow`, `ping`, `pulse` | shared |
| Type | `font`, `font-d`, `mono`, `fs-10-5` to `fs-54`, `fw-400` to `fw-700`, `lh-body` | shared |
| Legacy type | `fs-legacy-16`, `fs-legacy-20`, `fw-legacy-500`, `fs-legacy-markdown-h1` to `fs-legacy-markdown-h3` | shared; preserve existing sizes and weights outside the design scale |
| Layout | `nav-w`, `nav-w-rail`, `top-h`, `r-5` to `r-14`, `r-pill`, `r-legacy-4` (existing 4 px corners), `sp-2` to `sp-24` | shared |

The fonts are system fonts (Segoe UI Variable, then Segoe UI, Liberation Sans and Arial; Cascadia
Code for code), so no font file is downloaded. The page background is the `--glow` gradient over
`--bg`. Primary actions, such as the sign-in link and `.caller-button-primary`, use the `--btn`
gradient with white `--on-btn` text, which measures 5.2 to 5.7:1 on each gradient stop.

To add a token, put it in `GLOBAL_TOKENS` when both themes share it, or in both `dark` and `light`
of `THEME_TOKENS`. Register each text or graphic pair it forms in `TEXT_PAIRS` or `GRAPHIC_PAIRS`,
and use it through `theme.var()`.

Every text pair in `TEXT_PAIRS` meets WCAG 2.1 AA for normal text (4.5:1) and every graphic pair in
`GRAPHIC_PAIRS` the 3:1 non-text minimum, in both themes. Translucent tokens are blended over the
surface they sit on before measuring. Text on a graph node is measured on the node's fill
(`NODE_FILLS`), including a default agent's translucent fill over its default community's.
`tests/unit/test_theme.py` checks both lists. `line`,
`line-soft` and `line-strong` are decorative and never the only cue for a control, so they are not
graphic pairs. The design values that failed were changed, keeping their hue:

| Token | Dark | Light |
|-------|------|-------|
| `edge` | `#6876A5` | `#7A85A4` |
| `edge-soft` | `#6B769D` | `#7D859C` |
| `control-line` (new) | `#6B76A0` | `#7E859B` |
| `node-line` | `#6C7699` | `#7F8599` |
| `fg-subtle` | `#8894B8` | `#5D688C` |
| `warn`, `warn-ink` | design value | `#C96E06`, `#9F4908` |
| `ok`, `ok-ink` | design value | `#159946`, `#137136` |
| `voice-ink` | design value | `#0D6B85` |
| `agent-ink` | design value | `#047051` |

The theme uses the colour mode built into Reflex. A stored choice wins, then the operating
system's preference, then light. Reflex's script in the document head puts `light` or `dark` on
`<html>` before the first paint, so every view, including Login, **No access** and **Role
required**, paints in the right theme without a flash. Each theme sets `color-scheme`, so native
controls and scrollbars match it. Radix Themes uses `appearance="inherit"` and
`has_background=False`: its dialogs, selects and spinners follow the theme, and its root lets the
page glow show through.

```mermaid
flowchart TD
    Load[Page request: any route, including Login and No access] --> Head[Document head: token CSS and Reflex pre-paint script]
    Head --> Stored{"localStorage['theme']"}
    Stored -->|light or dark| Apply[Set the html class and color-scheme]
    Stored -->|system or missing| OS{"prefers-color-scheme: dark?"}
    Stored -->|unknown value| Media[No valid class: the token CSS follows the OS media query]
    OS -->|yes| Dark[dark]
    OS -->|no or no preference| Light[light]
    Dark --> Apply
    Light --> Apply
    Apply --> Paint[First paint in the resolved theme]
    Media --> Paint
    Paint --> Hydrate[React hydrates: Radix and the graph follow the same class]
    Hydrate --> Toggle[Theme button: switches in the browser only]
    Toggle -->|stores light or dark| Stored
    Toggle --> Apply
```

In both themes:

- Focus: every focusable element shows a 2 px `--focus` outline with a 2 px offset and a 6 px
  radius, graph nodes and edges included. The 6 px corners apply only while focused; at rest
  each control keeps its own radius.
- Forced colours (Windows high contrast): focus outlines use `Highlight`, controls and graph node
  borders use `CanvasText`, and the current page and selected items get a `Highlight` outline.
  Graph nodes keep their solid or dashed borders and their selected border width.
- Reduced motion: with `prefers-reduced-motion: reduce`, no animation or transition runs, and a
  loading spinner shows as a still ring.

## Graph Conventions

Default and custom nodes differ in fill, border style, icon and label, so the difference never
depends on color alone. Every graph colour is a `var(--…)` token from `theme.NODE_STYLES` and the
graph state:

| Kind | Fill | Border | Icon | Label |
|------|------|--------|------|-------|
| Default community or pre-defined agent | `--grp-def` | dashed `--node-line` | lock | Default |
| Custom community or agent | `--node-bg` | solid `--node-line` | pencil | Custom |
| Entry agent | as its kind | as its kind | flag in `--agent-ink` | Entry |
| Community nothing routes to | `--warn-soft` | as its kind | warning in `--warn-ink` | Unreachable |
| Community without an enabled entry | `--danger-soft` | as its kind | error in `--danger-ink` | Invalid |
| Disabled community or agent | as its kind | as its kind, fully opaque | as its kind | note "Disabled" |

Links between communities are 2 px `--edge` lines. Fixed links use `--edge-soft` with a dashed
stroke and the label "Fixed": at 3:1 the two colours are close, so a fixed link differs by its dash
and label, not by colour alone. Handovers are `--agent` lines, and every arrowhead takes its line's
colour. The canvas is `--canvas-bg` with a `--grid-dot` dot grid. The graph reads Reflex's
`ColorModeContext` and passes it to xyflow as `colorMode`, so on a theme switch the canvas, dots,
nodes, edges and controls redraw in the new theme without a reload.

```mermaid
flowchart LR
    subgraph Welcome[Welcome - Default]
        W[Welcome agent]
    end
    subgraph Routing[Routing - Default]
        R[Routing agent]
    end
    subgraph Goodbye[Goodbye - Default]
        G[Goodbye agent]
    end
    subgraph Billing[Custom community]
        E[Entry agent] --> H[Helper agent]
    end
    Welcome --> Routing
    Routing -->|routable| Billing
    Billing -. reachable from every community .-> Goodbye
```

Welcome always hands over to Routing, and Goodbye is reachable from every community; those links
are fixed. A link from Routing to a custom community makes it routable. Handovers join two agents
of the same custom community.

Node positions and collapsed communities are kept in this browser's local storage under
`caller-graph-view:<origin>:<user>`, at most 400 entries with the oldest removed first. They are
never sent to the server and are not part of a revision. The outline under the graph lists every
node in graph order and is the keyboard and screen-reader way to select one.

## Settings Page

The voice drop-down is built from the runtime's catalog in the status response, grouped by
language and labeled "Name — Language (accent), presentation", with the environment default
marked. The idle timeout accepts 30 to 120 seconds and the reply length limit 1 to the runtime's
limit; the reply length applies to text replies and delegated work, not to spoken output. The page
has its own draft and publishes only `conversationSettings` on top of the active revision. When
the runtime cannot be reached the settings are read-only with an explanation.

## Test Page Endings

A test the tester stops clears its conversation. A voice call the service ended after a goodbye
(see [server-side end](conversation-endpoints.md#server-side-end)) keeps its conversation, the
goodbye included, and adds a status row that says why it ended:

| `ended` code | Status row |
|--------------|------------|
| `inactivity` | The call ended because there was no response. |
| `time_limit` | The call reached its time limit and ended. |
| `ended_by_server` | The call was ended by the service. |

The conversation stays until the next start or a mode change. A test that failed shows its error
and "You can start a new test in a few seconds.", because the runtime frees a failed test's slot
within 30 seconds. The rows come from `SERVER_END_ROWS` in `management_app/state/test_console.py`.

## Tests

The browser suites under `code/management/tests/browser/` cover the frame (`test_frame.py`), the
Community and Agent page (`test_configuration_editor.py`), the Test page (`test_test_page.py`),
the Status page (`test_status_page.py`), the Settings page (`test_settings_page.py`),
the component gallery (`test_display.py`) and the two
themes (`test_theme.py`). They run
against the owned fixture host in `tests/editor_app.py`, which provides role-switchable sessions,
a runtime status double and delayed or failing responses. See [testing](testing.md).
