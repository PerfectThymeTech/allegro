# Feature Specification: Console v2 · Shared UI components: layout and data display

**Feature Branch**: `copilot/fix-98260977-1430241032-37f84bd1-67e5-44fc-8e7d-a9a5b0a1602b`

**Created**: 2026-12-14

**Issue**: #124

**Status**: Draft

**Input**: User description: "Issue #124: [Feature]: Console v2 · Shared UI components: layout and data display"

## Context

Part of the Allegro Console v2 redesign (parent issue #176). Today each page
of the management console lays itself out on its own: the dashboard builds
bordered link cards, the Status and Test pages draw definition lists with
literal colours, icons come from a general-purpose icon library, and the
Status page formats times as UTC text on the server. The only shared building
block is the data-area wrapper, which shows "Loading" after one second or an
error with **Retry**. There are no v2 cards, page headers, tiles, rows,
tables, meters, timelines or audit rows, and no empty state.

This feature delivers the v2 layout and data-display components once,
accessible and in both themes from #117 (Design tokens and light/dark theme),
so that every later v2 page issue builds from the same parts. A component
gallery in the test fixture host (not the product) shows every component and
state. #123 (Shared UI components: actions and form controls) is built in
parallel and owns buttons, chips, badges, form controls and toasts.

Names such as `--surface`, `--fg-subtle` or `--voice` are the design tokens
delivered by #117. Names such as `i-warn` are the design's icon symbols.

## Clarifications

### Session 2026-12-14

- Q: Should the three images in *Expected visuals or UX* be read as the look of the components only (with sample data), so that the gallery rebuilds each of them next to a catalogue of every component and state, while their real content stays with #130, #135 and #143? → A: Yes (A). The gallery catalogues every component, variant and state, plus three compositions with sample data: the dataset table, the Service health card, and the conversation card with its tiles and timeline. No real page content. (@marvinbuss, PR comment 7709379394)
- Q: How should selectable table rows and selectable list rows be reached and announced? → A: A. A selectable table is a single-select grid with one Tab stop: Up, Down, Home and End move between rows, Enter or Space selects, and the selection is announced. Selectable list rows are buttons, each its own Tab stop, that report their pressed state. (@marvinbuss, PR comment 7709379394)
- Q: Should the design's icons replace the current icon library on today's shell and pages in this feature, or only be used by the new components? → A: New components only (B). The shell and existing pages move to the design's icons when #127 and their page issues rebuild them. The current library (Lucide) stays as the fallback where the design has no icon. (@marvinbuss, PR comment 7709379394)
- Q: Is the shared time formatter in scope of this feature, and should today's Status page switch from its server-formatted UTC times to it? → A: Yes (A). This feature builds the formatter (24-hour times, short dates, the browser's time zone and its name), and the Status page's times switch to it now. (@marvinbuss, PR comment 7709379394)
- Q: Apart from the shared data-area wrapper, should today's pages be rebuilt on the new card and facts-list components in this feature? → A: No (A). Apart from the Status page's times, only the shared data-area wrapper changes (loading after one second, error with **Retry**); existing page cards and facts lists wait for their own redesigns. (@marvinbuss, PR comment 7709379394)
- Q: Once the Status page's check, last-success and last-call times use the shared formatter, how should each of them read? → A: A. Every Status time shows a short date, a 24-hour time with seconds and the zone's short name, in the browser's time zone ("11 Nov, 11:00:00 CET"); the page's layout doesn't change. (@marvinbuss, PR comment 7710774002)
- Q: Should a short date show the year when the instant isn't in the current year? → A: A. The year is added only when the instant falls outside the current year in the browser's time zone ("7 Dec 2025"). (@marvinbuss, PR comment 7710774002)
- Q: Should the gallery show one theme at a time and follow the console's theme switch, or show both themes side by side? → A: One theme at a time (A), switched with the console's existing theme switch; the tests check every component in both themes. (@marvinbuss, PR comment 7710774002)
- Q: While #123 (PR #189) and this feature are built in parallel, what do #123's controls and gallery use for this feature's icons, cards and tiles, and who switches them? → A: On #189 the maintainer chose temporary icons from the existing library and plain gallery containers in place of cards and tiles, with no second icon implementation and no waiting for the other pull request. Whichever of PR #188 and PR #189 merges second completes the switch of #123's controls and gallery to this feature's shared icons, cards and tiles, like the small-button handoff for **Retry** (FR-035). (@marvinbuss, PR comment 7710774002; #189 PR comment 7710774009)
- Q: Who replaces the stand-ins that this feature's gallery uses for #123's chips, copy button and buttons (in facts values, card right slots and the three compositions) with #123's real controls, and when? → A: A. Whichever of PR #188 and PR #189 merges second replaces all remaining gallery stand-ins with the real shared components, including #123's chips, **Copy** button and other buttons in facts values, card right slots and the three compositions, the same handoff as **Retry** (FR-035) and the reciprocal icons, cards and tiles rule (FR-036). Neither pull request waits for the other. (@marvinbuss, PR comment 7711029482)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Every page reads the same way (Priority: P1)

An editor or tester opens any v2 page and sees the same structure: a page
title with a subtitle and right-aligned actions, then cards, each with a
header (optional icon tile, title, sub-text, right slot) and a body. KPI
cards, large numbers, section labels and separators look the same wherever
they appear, and card grids collapse at the same width.

**Why this priority**: Page container, page header and card are the frame of
every later v2 page; nothing else can be laid out without them.

**Independent Test**: Open the gallery, switch it between the two themes with
the console's theme switch, and in each theme check the page
container, page header (regular and compact), cards (with and without header
parts, spanning two columns), the KPI card with a good and a bad delta, the
large number, section label and separator, at widths above and below
1180 px.

**Acceptance Scenarios**:

1. **Given** a page, **When** it renders, **Then** its container has 18 px
   top, 24 px side and 20 px bottom padding, and the flush variant has none.
2. **Given** a page header, **When** it renders, **Then** it shows a
   level-one heading in 650 24 px/1.2 `--font-d` with room for inline items, a
   `--fg-muted` subtitle 4 px below, actions right-aligned with 8 px gaps, and
   the row is bottom-aligned with 14 px below it. The compact variant uses an
   18 px heading (for bars such as "Agent Studio").
3. **Given** a card, **When** it renders, **Then** it has a `--surface` fill, a
   `--line` border, radius 14 and `--shadow`; its header has 14 px 16 px 0
   padding, an optional icon tile, a level-two heading in 14.5 px 650, a
   12 px `--fg-subtle` sub-text and a right slot; its body has 14 px 16 px
   16 px padding.
4. **Given** a card grid, **When** the width is 1180 px or less, **Then** four
   columns become two and multi-column layouts become one; a card can span two
   columns.
5. **Given** a KPI card, **When** it renders, **Then** it has 16 px padding, a
   12.5 px `--fg-muted` label with a 14 px icon, a value in 650 30 px tabular
   `--font-d`, a 12 px delta row ("▲ 8%" in 700, then "vs. yesterday" in
   `--fg-subtle`), and an empty slot for a sparkline from #128.
6. **Given** a KPI delta, **When** it renders, **Then** its colour is good
   (`--ok-ink`) or bad (`--danger-ink`) as the owner decides, whatever the
   arrow's direction, and assistive technology reads text such as
   "down 0.2 s, better".
7. **Given** a large number, section label or separator, **When** it renders,
   **Then** the number is 650 54 px tabular ("12"), the label is 10.5 px
   uppercase 700 `--fg-subtle` ("LAST TURN · TEXT · 00:38"), and the separator
   is a 1 px `--line` rule.

---

### User Story 2 - Operators scan and select table rows (Priority: P1)

An operator scanning a data table sees clear headers, end-aligned tabular
numbers and the selected row. They select a row with the mouse or the
keyboard, and a screen reader announces the headers and the selection. A
table with no rows says so in the owner's words.

**Why this priority**: Tables carry the datasets, conversations, judges and
releases lists of later page issues (#130, #131, #133).

**Independent Test**: In the gallery, tab into a selectable table, move with
Up, Down, Home and End, press Enter and Space, click another row, and check
that the table is one Tab stop, the selected style and the announced
selection; check the header, numeric, wrap and empty variants.

**Acceptance Scenarios**:

1. **Given** a data table, **When** it renders, **Then** headers are 10.5 px
   uppercase, 700, `--fg-subtle`, with 10 px 12 px padding, a `--line` rule and
   no wrapping; cells have 9 px 12 px padding with `--line-soft` rules (none on
   the last row); numeric columns are end-aligned and tabular; the wrap
   variant lets cells wrap.
2. **Given** selectable rows, **When** the pointer hovers a row, **Then** it
   shows `--hover`.
3. **Given** a selectable table, **When** the user tabs into it, **Then** it is
   a single-select grid with one Tab stop: focus lands on the selected row, or
   on the first row if none is selected; Up and Down move focus to the
   previous and next row, Home and End to the first and last; the next Tab
   leaves the table. Moving focus doesn't change the selection.
4. **Given** selectable rows, **When** the user clicks a row, or presses Enter
   or Space on the focused row, **Then** that row becomes selected: it shows
   `--sel-bg` and a 3 px `--voice` bar on its first cell, it is announced as
   selected, and the owner is told which row was chosen.
5. **Given** a table with no rows, **When** it renders, **Then** a one-line
   empty message in the owner's words shows inside the table.
6. **Given** a screen reader, **When** it reads a table, **Then** each cell is
   announced with its column header.

---

### User Story 3 - Lists, tiles, facts and icons are consistent (Priority: P1)

A user reads lists of services, checks, settings and people in the same
shapes everywhere: list rows with an icon tile, a title, a detail and a right
slot; tiles of label and value; check rows; facts as term and value. Icons are
the design's line icons, and icon tiles signal the kind of thing by colour and
symbol, never by colour alone.

**Why this priority**: These parts appear on almost every v2 page (Service
health, Needs attention, validation warnings, persona and estimate tiles), and
the navigation icons block #127.

**Independent Test**: In the gallery, check each list-row variant, the
selectable and "new" rows by mouse and keyboard, each tile kind, check and
checklist rows, a facts list with a chip and a copy button, every icon at each
size, and every icon-tile variant and size, in both themes and at a narrow
width.

**Acceptance Scenarios**:

1. **Given** tiles, **When** they render, **Then** each is a bordered
   `--surface-2` box with a small `--fg-subtle` label above a value:
   persona (3 columns, radius 9, 600 13 px value with an ellipsis), estimate
   (3 columns, radius 10, 15 px tabular value without wrapping), key-value
   (4 columns with 8 px gaps) and metric (2 columns, a value with an "of N"
   suffix and a meter); tiles wrap to fewer columns when narrow.
2. **Given** a list row, **When** it renders, **Then** it has three columns: a
   30 px icon tile, a bold title over a 12 px `--fg-subtle` detail (both
   truncating), and a right slot. The bordered variant has 9 px 10 px padding,
   radius 10 and `--surface-2`; the divided variant has a `--line-soft` rule
   between rows and none after the last; the plain variant has 11 px gaps.
3. **Given** a selectable list row, **When** it renders, **Then** it is a
   button, its own Tab stop, with 8 px padding and radius 10; hover shows
   `--hover`; a click, Enter or Space selects it; selected shows `--sel-bg`
   with a `--voice-line` border and the button reports its pressed state; the
   "new" variant is dashed `--line-strong` with `--fg-2` text.
4. **Given** a check row, **When** it renders, **Then** a 14 px icon starts the
   row: `i-warn` in `--warn-ink`, `i-check` in `--ok-ink`, or `i-clock` in
   `--fg-muted` for pending. A checklist row adds a bold name and a
   `--fg-subtle` detail.
5. **Given** a facts list, **When** it renders, **Then** it is a definition list
   with 96 px `--fg-subtle` terms and 12.5 px values, and a value can hold a
   chip or a copy button.
6. **Given** an icon, **When** it renders, **Then** it is the design's line
   icon on a 24-unit grid with a `currentColor` stroke of 1.75, round caps and
   no fill, at 18 px (default), 14 px, 11 px (stroke 2.2) or 22 px, optionally
   filled. Icons beside text are hidden from assistive technology; a lone icon
   takes its name from its control.
7. **Given** an icon tile, **When** it renders, **Then** it is 30 px with radius
   9 and a 14 px icon, in the variants ok, warn, voice, danger, agent, text,
   tool (soft fill and ink) and neutral (`--surface-3`, `--fg-2`), and also at
   42 px (radius 12) and 28 px (radius 8).
8. **Given** the gallery, **When** it renders the icon set, **Then** all 52
   symbols listed in **Icon set** show, each with its name.

---

### User Story 4 - Meters, timelines and audit rows read in order (Priority: P2)

A user reads a meter's value as text, follows a conversation timeline from
its first to its last event with times, and reads an audit log as a list of
sentences. A screen-reader user hears the same content in the same order.

**Why this priority**: These components serve the conversation detail
(#143), percentile groups (#128) and settings audit pages; they matter after
the frame, tables and lists.

**Independent Test**: In the gallery, check meters with one and several
segments, with and without a target, in each colour; a timeline with absolute
and relative times; and an audit log, with a screen reader or the
accessibility tree.

**Acceptance Scenarios**:

1. **Given** a meter, **When** it renders, **Then** it is a 6 px pill track
   (7 or 8 px variants) in `--surface-3` with segments 2 px apart; segments
   are `--agent` by default, or voice, text, tool, muted or warn, optionally
   with opacity.
2. **Given** any meter, **When** it renders, **Then** its value is also given as
   text; with a target, a 2 px `--fg-muted` marker crosses the track 3 px above
   and below at the target.
3. **Given** a timeline, **When** it renders, **Then** it is an ordered list
   with a `--line-strong` spine; each row has a 56 px end-aligned tabular time
   ("23:41:02" or "+0:04"), an 11 px dot ringed in `--surface` coloured voice,
   text, agent, tool, ok or neutral, and a bold event with a `--fg-subtle`
   detail ("lookup_invoice · 380 ms · ok"). The text, not the dot colour,
   carries the meaning.
4. **Given** audit rows, **When** they render, **Then** they are a list named
   "Audit log" under a `--line-soft` rule; each row has a 44 px time, a 14 px
   `--fg-subtle` icon (`i-user`, `i-quality`) and a sentence ("You changed the
   voice idle timeout to 45 s").

---

### User Story 5 - Waiting, failing and empty areas behave the same way (Priority: P1)

A user waiting for data sees nothing for the first second, then "Loading"
with a spinner, then the data, an error with **Retry**, or an empty state. An
inline notice explains a degraded state in one sentence.

**Why this priority**: Every data area of every page needs these states, and
the error state protects internal details (Principle II).

**Independent Test**: In the gallery, trigger a slow area, a failing area and
an empty area; check that "Loading" appears only after one second, that
**Retry** reloads only its area, and check each notice kind.

**Acceptance Scenarios**:

1. **Given** a data area loading, **When** one second passes without data,
   **Then** a spinner and "Loading" show as a status; nothing shows before
   then. A card-sized variant exists.
2. **Given** a failed data call, **When** the error renders, **Then** an alert
   box (`--danger-soft`, `--danger-ink`) shows a plain message without
   internal details, and **Retry**, which reloads only that area.
3. **Given** an area without data, **When** it renders, **Then** the empty
   state shows a neutral icon tile, a short title, one sentence and an
   optional action, in the owner's words ("No datasets yet").
4. **Given** an inline notice (info, warning or danger), **When** it renders,
   **Then** it shows an icon and a sentence on the matching ghost fill with a
   line border ("The runtime can't be reached. Settings are read-only.").

---

### User Story 6 - Times read the same everywhere (Priority: P2)

A user sees every absolute time and date in one format, in their browser's
time zone, and a card can name the zone ("times in CET").

**Why this priority**: Times appear on Service health, conversations, audit
rows and releases; one formatter lets #168 switch the zone in one place.

**Independent Test**: In the gallery, render fixed instants in browsers set to
different time zones, including instants on either side of local midnight and
an instant from another year, and check the time, the date and the zone name;
open the Status page in a browser set to a non-UTC zone and check that its
times are local.

**Acceptance Scenarios**:

1. **Given** any absolute time or date, **When** it renders, **Then** one
   shared formatter gives 24-hour times ("23:43") and short dates ("7 Dec") in
   the browser's time zone; a date outside the current year in that zone also
   shows the year ("7 Dec 2025").
2. **Given** a card that names the zone, **When** it renders, **Then** it shows
   the browser zone's short name ("times in CET").
3. **Given** an instant just before or after local midnight, **When** it
   renders, **Then** the date is the local calendar date, not the UTC date.
4. **Given** the Status page, **When** it shows its check, last-success and
   last-call times, **Then** the browser formats each of them with the shared
   formatter as a short date, a 24-hour time with seconds and the zone's short
   name, in its time zone, in place of the server's UTC text: in a Berlin
   browser, a check at 10:00 UTC on 11 November reads "11 Nov, 11:00:00 CET"
   and a last call "Succeeded at 11 Nov, 10:58:12 CET". The page's layout
   doesn't change, and "Never" and "No call yet" stay as they are.

---

### Edge Cases

- **Very long titles, details, tile values or table cells**: they truncate
  with an ellipsis where the component says so (list-row title and detail,
  persona tile value); table cells don't wrap unless the wrap variant is used,
  and the table scrolls horizontally inside its card rather than overflowing
  the page.
- **Meter values outside 0–100 % or segments summing above the total**: the
  drawn segments are clamped to the track; the text states the real value.
- **Meter with no value**: the track is empty and the text says so.
- **Target marker at 0 % or 100 %**: the marker stays inside the track's
  bounds.
- **Selectable table with no selection**: no row shows the selected style; the
  table's one Tab stop lands on the first row.
- **Selected row removed by the owner**: no row stays selected.
- **Up on the first row or Down on the last row**: focus stays where it is.
- **Data arrives before one second**: "Loading" never shows.
- **Retry fails again**: the error stays, and **Retry** stays available; a
  slow retry shows "Loading" again only after one second.
- **Unknown icon name**: an automated check fails; nothing renders in its
  place in the product. An icon the design lacks comes from the fallback
  library by its own name (FR-016), never by a design name.
- **Invalid or missing time**: the formatter shows an en dash ("–") instead of
  a wrong time.
- **Time zone the browser cannot name**: the zone label falls back to the UTC
  offset ("UTC+1").
- **Browser set to another language or to 12-hour times**: times stay 24-hour
  and dates keep the "7 Dec" and "7 Dec 2025" shapes; only the time zone
  follows the browser.
- **Around New Year**: the year shows only when the instant's year in the
  browser's time zone differs from the current year there; an instant at
  23:30 UTC on 31 December that is already 1 January locally counts as the
  new year.
- **Reduced motion**: the loading spinner doesn't spin; "Loading" still shows.
- **Forced-colours mode**: selected rows, meter segments, timeline dots and
  icon tiles remain distinguishable by border or text.

## Requirements *(mandatory)*

### Functional Requirements

**Layout**

- **FR-001**: The console MUST provide a page container with 18 px 24 px 20 px
  padding and a flush variant without padding.
- **FR-002**: The console MUST provide a page header as described in User
  Story 1, scenario 2, including the compact 18 px variant. The page title
  MUST be the page's only level-one heading.
- **FR-003**: The console MUST provide a card with header and body as described
  in User Story 1, scenario 3. Card titles MUST be level-two headings so that
  headings stay in order.
- **FR-004**: The console MUST provide a card grid that shows four columns
  above 1180 px and two at or below, collapses multi-column layouts to one at
  or below 1180 px, and lets a card span two columns.
- **FR-005**: The console MUST provide a KPI card as described in User Story 1,
  scenario 5, with an empty sparkline slot for #128.
- **FR-006**: A KPI delta's colour MUST follow the owner's good or bad
  judgement, independent of the arrow, and MUST expose a text alternative
  that states direction, amount and judgement ("down 0.2 s, better"). The
  arrow is hidden from assistive technology.
- **FR-007**: The console MUST provide a large number, a section label and a
  separator as described in User Story 1, scenario 7.

**Tiles, rows and facts**

- **FR-008**: The console MUST provide persona, estimate, key-value and metric
  tiles as described in User Story 3, scenario 1, that wrap to fewer columns
  when narrow.
- **FR-009**: The console MUST provide list rows in bordered, divided and plain
  variants as described in User Story 3, scenario 2. A group of rows MUST be
  exposed as a list.
- **FR-010**: The console MUST provide selectable list rows and a "new" row
  variant as described in User Story 3, scenario 3. Each row MUST be a
  button with its own Tab stop, selected by click, Enter or Space, and a
  selectable row MUST report its pressed state to assistive technology.
- **FR-011**: The console MUST provide check rows and checklist rows as
  described in User Story 3, scenario 4. The state MUST also be given as text
  (for example "Warning", "Done", "Pending") to assistive technology.
- **FR-012**: The console MUST provide a facts list as a definition list with
  96 px terms and 12.5 px values whose value can hold a chip or a copy button.

**Icons**

- **FR-013**: The console MUST provide the design's 52-symbol icon set listed in
  **Icon set**, drawn on a 24-unit grid with a `currentColor` stroke of 1.75,
  round caps and joins and no fill, at 18 px (default), 14 px, 11 px (stroke
  2.2) or 22 px, with a filled option.
- **FR-014**: An icon beside visible text MUST be hidden from assistive
  technology; an icon that is the only content of a control MUST take its
  accessible name from that control.
- **FR-015**: The console MUST provide icon tiles in the variants and sizes
  described in User Story 3, scenario 7.
- **FR-016**: The new components MUST use the design's icons. Where the design
  has no icon, a component MAY use the current general-purpose icon library
  (Lucide) as a named fallback, drawn at the same sizes and stroke. The shell
  and existing pages keep their current icons; they move to the design's
  icons when #127 and their page issues rebuild them.

**Tables and meters**

- **FR-017**: The console MUST provide a data table with header, cell, numeric
  and wrap styles as described in User Story 2, scenario 1, using real table
  semantics so that each cell is announced with its column header.
- **FR-018**: A selectable table MUST be a single-select grid with one Tab
  stop, as described in User Story 2, scenarios 3 and 4: Up, Down, Home and
  End move focus between rows without selecting; click, Enter or Space on a
  row selects it. Rows MUST show `--hover` on hover and, when selected,
  `--sel-bg` and a 3 px `--voice` bar on the first cell. The selected row MUST
  be announced as selected, and the component MUST report the chosen row to
  the owner.
- **FR-019**: A table with no rows MUST show a one-line empty message, given by
  the owner, inside the table.
- **FR-020**: The console MUST provide meters as described in User Story 4,
  scenario 1, with an optional target marker (scenario 2). Every meter MUST
  give its value as text, and segments MUST be clamped to the track.

**Timeline and audit**

- **FR-021**: The console MUST provide a timeline as an ordered list as
  described in User Story 4, scenario 3; the dot is decorative and the event
  text carries the meaning.
- **FR-022**: The console MUST provide audit rows as a list named "Audit log" as
  described in User Story 4, scenario 4; the icon is decorative.

**States**

- **FR-023**: The console MUST provide a loading state that shows nothing for
  the first second and then a spinner with "Loading" exposed as a status, in a
  page-area and a card-sized variant.
- **FR-024**: The console MUST provide an error state exposed as an alert, on
  `--danger-soft` with `--danger-ink`, with a plain message given by the owner
  and **Retry** that reloads only that area. It MUST NOT show internal
  details (exception text, status codes, identifiers, request content).
- **FR-025**: The console MUST provide an empty state with a neutral icon tile,
  a short title, one sentence and an optional action, all given by the owner.
- **FR-026**: The console MUST provide inline notices (info, warning, danger)
  with an icon and a sentence on the matching ghost fill with a line border.
- **FR-027**: Today's shared data-area wrapper (loading after one second, error
  with **Retry**) MUST use these loading and error states, with its behaviour
  for existing pages unchanged. Apart from this wrapper and the Status page's
  times (FR-028), existing pages, including their cards and definition lists,
  MUST stay as they are; their own redesigns move them to the new components.

**Time**

- **FR-028**: The console MUST format absolute times and dates in the browser
  with one shared formatter: 24-hour times ("23:43", "23:41:02"), short dates
  ("7 Dec", with the year only outside the current year: "7 Dec 2025"), in
  the browser's time zone, and the zone's short name for cards that state it
  ("times in CET"); invalid times show "–". The Status page's times MUST
  switch from the server's UTC text to this formatter, each as a short date,
  a 24-hour time with seconds and the zone's short name ("11 Nov, 11:00:00
  CET"), as described in User Story 6, scenario 4; the server passes
  the instants unformatted, and the page's layout doesn't change.
- **FR-029**: The time zone MUST be chosen in one place, so that #168 can
  switch it without changing any component.

**Constraints, gallery, tests and documentation**

- **FR-030**: The components MUST fetch no data; their owners load, bound and
  page the data and pass it in.
- **FR-031**: Every component MUST use the #117 tokens (no literal colours) and
  MUST meet WCAG 2.1 AA in both themes, including contrast for warn meters
  (the #117 fix) and no colour-only meaning.
- **FR-032**: The test fixture host (not the product) MUST show a gallery of
  every component, variant and state in this specification, with sample data
  only, in one theme at a time, switched with the console's existing theme
  switch. Next to this catalogue, it MUST rebuild the three
  compositions of the issue's images with sample data: the dataset table
  with "GPT-Live samples" selected, the "Service health" card with three
  divided rows, and the conversation card with key-value tiles and a
  timeline. Their real content stays with #130, #135 and #143.
- **FR-033**: Automated browser tests on the gallery MUST cover the semantics
  (table, list, definition list, ordered list, headings, status and alert),
  row selection by mouse and keyboard (the table's one Tab stop and arrow
  keys, the list rows' pressed state), the one-second loading delay,
  **Retry** reloading only its area, the time formatter (time zones,
  midnight and the year rule), the Status page's local times, and every
  component in both themes.
- **FR-034**: The maintained documentation MUST describe the components (layout,
  data display and states) in the management frontend guide, replacing the
  "Data areas share one wrapper" bullet, and the gallery tests in the testing
  guide.
- **FR-035**: Until #123's small button is available, **Retry** MUST use the
  console's existing button style; whichever of #123 and this feature merges
  second switches it to the small button.
- **FR-036**: Until this feature merges, #123's controls and gallery (PR #189)
  use temporary icons from the existing library and plain containers in
  place of cards and tiles. If this feature merges after #123, it MUST
  complete the switch: #123's controls take their icons from this feature's
  icon set (the current library stays the fallback only where the design has
  no icon, FR-016), and #123's gallery compositions sit in this feature's
  cards and tiles, with no second icon implementation left behind. If #123
  merges second, #123 completes that switch.
- **FR-037**: Until #123 merges, this feature's gallery uses the console's
  existing buttons and plain text in place of #123's chips, copy button and
  other buttons (in facts values, card right slots and the three
  compositions of FR-032). If this feature merges after #123, it MUST
  replace every remaining stand-in with #123's real components; if #123
  merges second, #123 replaces them. Neither pull request waits for the
  other.

### Key Entities

- **Component**: a reusable building block with variants and slots, taking
  its content from its owner; it holds no data of its own.
- **Selection**: which row of a selectable table or list is chosen; owned by
  the owner, shown and announced by the component.
- **Data-area state**: loading, loaded, empty or failed, owned by the area's
  owner; the component only renders it.
- **Time display**: an instant plus the chosen time zone, rendered as a time, a
  date or a zone name.

## Icon set

The design's 52 symbols (design lines 667–722):

- **Navigation**: `i-overview`, `i-studio`, `i-test`, `i-conv`, `i-quality`,
  `i-release`, `i-channels`, `i-status`.
- **Shell**: `i-phone`, `i-search`, `i-bell`, `i-help`, `i-sun`, `i-moon`.
- **Audio and chat**: `i-mic`, `i-mic-off`, `i-speaker`, `i-chat`, `i-send`,
  `i-play`, `i-stop`.
- **Actions and states**: `i-plus`, `i-minus`, `i-lock`, `i-warn`, `i-check`,
  `i-x`, `i-chev-r`, `i-chev-d`, `i-copy`, `i-more`, `i-flag`, `i-bolt`,
  `i-handover`, `i-clock`, `i-shield`, `i-branch`, `i-filter`, `i-sparkle`,
  `i-eye`, `i-history`, `i-refresh`.
- **Objects**: `i-headset`, `i-user`, `i-fit`, `i-list`, `i-globe`,
  `i-layers`, `i-dataset`, `i-bot`, `i-judge`, `i-sim`.

The brand glyph belongs to #127.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The gallery shows 100% of the components, variants and states in
  this specification in each theme, one theme at a time through the console's
  theme switch.
- **SC-002**: 100% of text pairs used by the components measure at least 4.5:1
  and 100% of graphic pairs (meter segments, target markers, icon-tile icons,
  selection bar) at least 3:1, in both themes.
- **SC-003**: A keyboard user can select any row of a selectable table or list
  without a mouse, a selectable table adds exactly one Tab stop whatever its
  row count, and a screen reader announces the selection, in 100% of gallery
  tests.
- **SC-004**: "Loading" appears 0 times for data that arrives within one second
  and every time for data that takes longer; **Retry** reloads exactly one
  area.
- **SC-005**: Error states show 0 internal details (exception text, status
  codes, identifiers).
- **SC-006**: The formatter gives the expected local time, date and zone name
  for every tested zone, including instants on either side of local midnight,
  and shows the year for 100% of tested instants outside the current year and
  for none inside it.
- **SC-007**: 0 literal colours in the new component files, as reported by the
  #117 guard, and 0 data requests made by any component.
- **SC-008**: The existing browser tests keep passing; only the Status page's
  time assertions change, to the local format.
- **SC-009**: Once both #123 and this feature have merged, 0 stand-ins remain
  in either gallery: this gallery shows #123's real chips, copy button and
  buttons, and #123's controls and gallery use this feature's icons, cards
  and tiles (FR-035 to FR-037).

## Assumptions

- #117's tokens and literal-colour guard are merged and available.
- The gallery lives only in the test fixture host and is never routed in the
  product.
- Page content (which page uses which component, and its copy) belongs to the
  page issues; this feature changes existing pages only where FR-027 and
  FR-028 say so (the shared data-area wrapper and the Status page's times).
- Buttons, chips, badges, form controls and toasts come from #123, which is
  built in parallel. The handoffs between the two pull requests follow
  FR-035 (**Retry**), FR-036 (#123's icons, cards and tiles) and FR-037 (this
  gallery's stand-ins for #123's controls): whichever merges second
  completes them.
- Sparklines and other charts come from #128; the KPI card leaves a slot.
- The design has no empty, loading or error states and its clickable rows
  can't be reached with the keyboard; this feature adds those states and
  keyboard support.
- The design's sample values (names, numbers, times) are sample data only.
- No server-side data, contract or infrastructure change is needed.
