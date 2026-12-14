# Feature Specification: Console v2 · Shared UI components: actions and form controls

**Feature Branch**: `copilot/fix-98260977-1430241032-70f86293-9f84-4e1a-851d-37afa17affd7`

**Created**: 2026-12-14

**Issue**: #123

**Status**: Draft

**Input**: User description: "Issue #123: [Feature]: Console v2 · Shared UI components: actions and form controls"

## Context

Part of the Allegro Console v2 redesign (parent issue #176). Today each page
builds its controls from library defaults with local styles: outline buttons
in the frame and the profile dialog, the `.caller-button` and `.caller-input`
classes of the frame stylesheet, and local colours on the Test page. There are
no v2 chips, count badges, segmented controls, switches, sliders or steppers,
no byte counter and no toast. Every v2 screen uses the same small set of
controls, and about 40 later issues would otherwise each build their own.

This feature delivers the v2 actions and form controls once, accessible and in
both themes, built from the design tokens of #117 (merged), and shows every
variant and state in a gallery in the browser-test fixture host. Issue #124
(Shared UI components: layout and data display) delivers cards, tables, lists,
icons and states in parallel.

## Clarifications

### Session 2026-12-14

- Q: Should the gallery be one "Actions and form controls" section, grouped by control family, showing one theme at a time with the existing theme button, and ending with three sample compositions that rebuild the issue's screenshots from the new controls? → A: Yes (A). One gallery section grouped by control family, with the states as labelled examples; one theme at a time through the existing theme button; plus all three screenshot compositions with sample data. (@marvinbuss, PR comment 7709379412)
- Q: Should today's pages switch to the new controls in this feature, or should this feature only build the controls and the gallery? → A: New controls and gallery only (A). Existing pages adopt the controls during their own v2 redesigns, not here. (@marvinbuss, PR comment 7709379412)
- Q: How should disabled controls look? → A: Muted theme tokens (B): a `--surface-3` fill, a `--fg-subtle` label and icon and a `--line` border, with text at least 4.5:1; no gradient, shadow or hover change; a not-allowed pointer. (@marvinbuss, PR comment 7709379412)
- Q: From which point should a byte counter turn to the warning colour? → A: From 90% of the limit, rounded up (A), for example 3,687 of 4,096 bytes. (@marvinbuss, PR comment 7709379412)
- Q: Should a toast stay visible while the pointer is over it, or always hide after about 3.4 s? → A: Pause on hover (A): dismissal pauses while the pointer is over the toast and the full 3.4 s restart when it leaves; the toast is announced once and never takes focus. (@marvinbuss, PR comment 7709379412)
- Q: Until #124 (layout and data display) merges, what should this feature's controls and gallery use for the parts #124 owns: the design icons the controls need and the cards and tiles around the three gallery compositions? → A: Stand-ins (A): icons from the console's existing icon library for now, and plain gallery containers in place of cards and tiles. Whichever pull request merges second (#188 for #124 or #189 for this feature) completes the switch to #124's shared icons, cards and tiles. No duplicate icon implementation, and neither waits for the other before work begins. (@marvinbuss, PR comment 7710774009)
- Q: When a slider shows a value that isn't on a step (it came from stored data, for example 47 s on a 5 s step), where should the keys take it? → A: To the next step in the direction pressed (A). The stored off-step value shows until the user interacts; arrow keys go to the next step in that direction (from 47: Right 50, Left 45); Page Up and Page Down go to the tenth step in that direction, capped at the limit (from 47: Page Up 95); Home and End go to the minimum and maximum. (@marvinbuss, PR comment 7710774009)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Actions and labels mean the same everywhere (Priority: P1)

An editor sees the same buttons, chips, count badges and status dots on every
v2 screen, so "draft", "warning" and "live" always look and read the same. A
screen-reader user hears every button's name and state, including icon-only
buttons, and a disabled or busy button can't be activated by mistake.

**Why this priority**: Buttons and chips appear on every later v2 screen, and
#127 (App shell v2) is blocked on the icon button and the count badge.

**Independent Test**: Open the gallery's actions section in each theme. Check
every button, chip, badge and dot variant against the dimensions and tokens
below, activate each button by mouse and keyboard, and check the name, role
and state that assistive technology reports.

**Acceptance Scenarios**:

1. **Given** a default button, **When** it renders, **Then** it is 34 px high
   with 0 13 px padding, radius 9, a `--line` border and a `--surface-2` fill,
   in 600 13 px `--fg`, with an optional 14 px icon; on hover its border
   becomes `--line-strong`.
2. **Given** the button variants, **When** they render, **Then** primary has
   no border, white text, the `--btn` gradient and the blue button shadow;
   ghost is transparent in `--fg-2` with `--hover` on hover; sm is 28 px,
   12.5 px, radius 7; icon is a 34 px square (28 px when small); danger is
   `--danger-ink` on `--danger-soft` with a `--danger-line` border; wide is
   full width, 40 px, 14 px.
3. **Given** an icon-only button, **When** it renders, **Then** it has an
   accessible name (for example "Copy conversation id") that also shows as a
   tooltip on hover and on keyboard focus.
4. **Given** a button that navigates, **When** it renders, **Then** it is a
   link styled as a button.
5. **Given** a disabled button, **When** a user clicks it or presses Enter or
   Space on it, **Then** nothing happens, assistive technology reports it as
   disabled, and it looks muted: a `--surface-3` fill, a `--fg-subtle` label
   and icon, a `--line` border, no gradient, shadow or hover change, and a
   not-allowed pointer.
6. **Given** a busy button, **When** it renders, **Then** it can't be
   activated, shows a spinner in place of its icon, keeps its width, and
   announces "Working".
7. **Given** a chip, **When** it renders, **Then** it is 22 px high with 0 8 px
   padding and a pill shape, in 600 11.5 px, with `--chip-bg`, `--fg-2` and a
   `--line` border, and an optional 12 px icon or 8 px dot; a small chip is
   18 px high in 10.5 px.
8. **Given** the chip variants voice, text, agent, warn, danger and ok,
   **When** they render, **Then** each uses its family's soft fill, ink and
   line; tool uses its soft fill and ink without a border; draft is
   transparent with a dashed `--text-line` border and `--text-ink` text;
   gating uses the ok colours with an `i-shield` icon.
9. **Given** a count badge, **When** it renders, **Then** it is 19 px,
   pill-shaped, 700 11 px: default `--chip-bg` with `--fg-muted`; live
   `--ok-soft` with `--ok-ink` and a 6 px dot; warn and ok in their family's
   colours; draft `--text-soft` with `--text-ink`.
10. **Given** a status dot, **When** it renders, **Then** it is 8 px in the
    current colour, hidden from screen readers and always next to text that
    states the state; the live variant is `--ok` with a 2 s ping ring growing
    to 7 px.

---

### User Story 2 - Editors see byte limits while they type (Priority: P1)

An editor writing a prompt sees "315 of 4,096 bytes" under the field as they
type, sees the counter turn to a warning colour as they approach the limit,
and gets a clear "Too long by N bytes." message before saving a text the
server would reject. Fields have labels, notes and hints that assistive
technology reads with the control.

**Why this priority**: Prompt and description fields have byte limits on the
server today; editors find out only after saving. Every later editor issue
(#129, #130, #131) reuses this field.

**Independent Test**: In the gallery's fields section, type ASCII and
multibyte text (accented letters, CJK, emoji) into a field with a byte limit,
and compare the counter with the server's UTF-8 count at, just below and just
above the warning threshold and the limit.

**Acceptance Scenarios**:

1. **Given** a field, **When** it renders, **Then** its label (12.5 px 600
   `--fg-2`) is programmatically tied to the control; the label row can hold a
   chip ("30 s → 45 s", "Default") and a right-aligned note in 11.5 px
   `--fg-subtle` ("Range 80 to 100%"); and a 12 px `--fg-subtle` hint below,
   optionally with an icon, is linked to the control as its description.
2. **Given** a field with a byte limit, **When** the user types, **Then** the
   counter shows "x of y bytes" with thousands separators ("315 of 4,096
   bytes"), counting UTF-8 bytes exactly as the server does.
3. **Given** a field with a byte limit, **When** its content reaches the
   warning threshold, 90% of the limit rounded up to a whole byte (3,687 of
   4,096 bytes; 922 of 1,024; 11,060 of 12,288), **Then** the counter shows
   in `--warn-ink`; one byte below the threshold it doesn't.
4. **Given** a field whose content is over its byte limit, **When** it
   renders, **Then** the counter shows in `--danger-ink`, the field is marked
   invalid, and "Too long by N bytes." is announced once (not on every
   further keystroke).
5. **Given** an input, **When** it renders, **Then** it is at least 34 px high
   with 7 px 10 px padding, radius 8, a `--surface-2` fill and a control
   border, in 13 px, with an optional leading icon.
6. **Given** a textarea, **When** it renders, **Then** it has 10 px 12 px
   padding, radius 9, a `--code-bg` fill and a control border, in mono
   12.5/1.6 `--fg-2` with line breaks kept; the prose variant uses 13/1.5
   `--font`; it can be read-only or editable; and it grows with its content up
   to a maximum height, then scrolls.
7. **Given** an invalid field, **When** it renders, **Then** its border is
   `--danger`, a `--danger-ink` message shows below it, and the control is
   marked invalid for assistive technology.

---

### User Story 3 - Keyboard users operate every control (Priority: P1)

A keyboard user operates every tab set, segmented control, switch, slider,
stepper and select trigger without a mouse and without getting trapped, and
always sees where focus is.

**Why this priority**: WCAG 2.1.1, 2.1.2 and 2.4.7 are project constraints,
and the prototype's tabs, segmented controls and select triggers work with
clicks only.

**Independent Test**: In the gallery, reach and operate each control with Tab,
Shift+Tab, the arrow keys, Home, End, Page Up, Page Down, Enter, Space and
Esc only, and check the reported state after each key.

**Acceptance Scenarios**:

1. **Given** a segmented control, **When** it renders, **Then** it is a named
   group ("Time range") with 3 px padding, radius 9, a `--surface-2` fill and a
   control border; its options are 26 px with radius 6, in 600 12.5 px
   `--fg-muted`, with optional 13 px icons.
2. **Given** a segmented control, **When** the user clicks an option or presses
   Enter or Space on it, **Then** that option is the only one reported as
   pressed, and it shows a `--surface` fill, `--fg` text and an inset line.
3. **Given** tabs, **When** they render, **Then** a named tab list sits on a
   `--line` bottom border; tabs are 38 px, in 600 13 px `--fg-muted`; the
   selected tab is `--fg` with a 2 px `--tempo` underline inset 8 px.
4. **Given** the tab list has focus, **When** the user presses Left, Right,
   Home or End, **Then** the selection moves (wrapping at the ends), only the
   selected tab is in the Tab order, Tab moves into the selected panel, and the
   other panels are hidden.
5. **Given** a switch, **When** it renders, **Then** it is 34×20 px with a
   14 px knob: off is a `--surface-3` track, a control border and a
   `--fg-subtle` knob at the start; on is an `--agent-soft` track, an `--agent`
   border and an `--agent` knob at the end.
6. **Given** a switch has focus, **When** the user presses Space, **Then** it
   toggles; it is reported as a switch with its checked state and a name
   ("Quiet update on delegation"), and optional "On" or "Off" text follows its
   state.
7. **Given** a slider, **When** it renders, **Then** it is 28 px high with a
   6 px `--surface-3` track, a `--voice` (or `--ok`) fill, an 18 px thumb with
   a `--surface` centre and a 3 px border in the fill colour, and a `--mono`
   value on the right ("45 s", "95%").
8. **Given** a slider has focus, **When** the user presses an arrow key, Page Up
   or Page Down, Home or End, **Then** the value moves by one step, ten steps,
   or to the minimum or maximum; it reports its minimum, maximum, value and
   value text ("45 seconds"); dragging the thumb and clicking the track also
   set the value.
9. **Given** a stepper, **When** it renders, **Then** 28 px minus and plus
   buttons sit around a tabular value inside a control border with radius 8;
   the owner names the buttons ("Fewer conversations", "More conversations");
   each button is disabled at its limit; and the new value is announced when it
   changes.
10. **Given** a select trigger (an input-styled button ending in `i-chev-d`, for
    example "Target · Draft R14"), **When** the user activates it, **Then** a
    list opens; the arrow keys move through the options, Enter picks one, Esc
    closes the list, and focus returns to the trigger.
11. **Given** a key hint, **When** it renders, **Then** it is 600 11 px with
    3 px 6 px padding, radius 5 and a `--line` border (2 px at the bottom), in
    `--surface-2` and `--fg-muted` ("Ctrl K", "Enter", "Esc", "↑").

---

### User Story 4 - Short confirmations reach everyone (Priority: P2)

After an action such as "Run checks again", a user sees a short toast ("Checks
run again. All services answered.") and a screen-reader user hears it, without
focus moving. The toast only confirms a result that is also visible on the
page.

**Why this priority**: Status messages must reach assistive technology (WCAG
4.1.3), but toasts are secondary confirmation, not primary content.

**Independent Test**: In the gallery, trigger two toasts in a row and check the
live region's content, focus, position, timing and replacement.

**Acceptance Scenarios**:

1. **Given** a toast is triggered, **When** it shows, **Then** it appears 24 px
   above the bottom of the viewport, centred, at most 620 px wide, in 600 13 px
   with radius 10 and inverted colours (`--fg` background, `--bg` text); it
   fades and slides in over 0.25 s and hides after about 3.4 s.
2. **Given** a toast is showing, **When** a newer toast is triggered, **Then**
   the newer one replaces it and its timer starts again.
3. **Given** any page, **When** it loads, **Then** one persistent polite status
   region exists, and each toast is announced through it without moving focus.
4. **Given** a toast is showing, **When** the pointer moves over it, **Then**
   it stays visible for as long as the pointer is over it, and when the
   pointer leaves, the full 3.4 s start again; pausing and restarting don't
   announce the toast again, and the toast never takes focus.

---

### User Story 5 - Readable and calm in both themes (Priority: P2)

A user in the dark or the light theme sees readable text, a visible boundary
and a visible focus outline on every control. A user who asked for reduced
motion sees no ping, slide or fade.

**Why this priority**: These are project accessibility constraints that every
control must meet, but they are verified across the other stories' controls.

**Independent Test**: Run the contrast check over every control pair and run
the gallery browser tests in both themes and with reduced motion.

**Acceptance Scenarios**:

1. **Given** either theme, **When** any control renders, **Then** its text
   measures at least 4.5:1 against its fill and any boundary that identifies
   the control measures at least 3:1 against the surface it sits on.
2. **Given** either theme, **When** any control receives keyboard focus,
   **Then** it shows the focus outline defined by #117.
3. **Given** reduced motion, **When** controls change state or a toast shows,
   **Then** nothing pings, slides or fades; the state change is immediate.
4. **Given** the gallery, **When** it opens, **Then** one "Actions and form
   controls" section shows every control, variant and state in this
   specification, grouped by control family (Buttons; Chips, badges and dots;
   Segmented control and tabs; Switch, slider and stepper; Fields, inputs,
   select trigger and textareas; Key hints and toast), with each state
   (default, hover, focus, disabled, busy, invalid, over limit) as a labelled
   example.
5. **Given** the gallery, **When** the user switches the theme with the
   existing theme button, **Then** the whole section shows in the other
   theme; one theme shows at a time.
6. **Given** the gallery, **When** it opens, **Then** it ends with three
   compositions that rebuild the issue's three screenshots from the new
   controls with sample data: the run setup (select trigger "Target" with
   the draft chip "Draft R14", the "Conversations per caller" stepper, the
   "Vary voice, accent and noise" switch and the wide primary "Start run");
   the idle-timeout setting (draft chip "30 s → 45 s", the slider at "45 s"
   with its hint, and the "Quiet update on delegation" switch with "On"); and
   the agent editor (the chips "Changed in draft", "2 tools" and "2
   handovers", the "Agent enabled" switch, the tabs "Instructions",
   "Handovers", "Tools" and "History", the "Show the stack for" segmented
   control, the hint with "55 of 1,024 bytes", and the small buttons "Preview
   full prompt" and "Try in Test Lab").

---

### Edge Cases

- **Multibyte input**: an emoji counts 4 bytes, a CJK character 3, an accented
  Latin letter 2; a user-perceived character made of several code points
  (flags, joined emoji) counts every code point's bytes, as the server does.
- **Line breaks**: a line break counts as one byte, as the browser submits it
  and the server counts it.
- **Exactly at the limit**: the content is valid and the counter shows the
  warning colour, not the danger colour.
- **Pasting over the limit**: the paste is kept (not truncated), and the field
  shows the over-limit state.
- **Going back under the limit**: the invalid state and message clear; going
  over again announces the message once more.
- **The server rejects a text the counter accepted**: the server's error is
  shown; the counter only informs (Principle II).
- **Stepper at a limit**: the button at that limit is disabled; focus that was
  on it moves to the other stepper button so focus is never lost.
- **Slider value between steps** (from data, for example 47 s on a 5 s step,
  where a step is the minimum plus a whole number of step sizes): the slider
  shows the stored value as it is until the user interacts. Arrow keys go to
  the next step in the direction pressed (Right 50, Left 45); Page Up and Page
  Down go to the tenth step in that direction, capped at the limit (Page Up
  95); Home and End go to the minimum and maximum.
- **Tab set with one tab**: it still renders as a tab list; arrow keys keep
  the selection on that tab.
- **Long labels** in buttons, chips, tabs or segmented options: text is not
  clipped without a way to read it; buttons and chips keep their height.
- **Toasts triggered in quick succession**: only the newest shows and is
  announced; earlier ones are not queued. If the pointer is over the toast
  when a newer one replaces it, the newer one stays until the pointer leaves,
  then hides after the full 3.4 s.
- **Busy button whose action ends**: the label and icon come back, and the
  button keeps focus if it had it.
- **Forced-colours mode**: control boundaries, the switch state, the selected
  tab and segmented option, and the focus outline stay visible.

## Requirements *(mandatory)*

### Functional Requirements

**Actions**

- **FR-001**: The console MUST provide a shared button with the default,
  primary, ghost, danger, small, icon-only (34 px or 28 px small) and wide
  variants, styled from the design tokens as in User Story 1.
- **FR-002**: An icon-only button MUST require an accessible name from its
  owner and show that name as a tooltip on pointer hover and on keyboard
  focus.
- **FR-003**: A button that navigates MUST be a link styled as a button.
- **FR-004**: A disabled or busy button MUST NOT be activatable by pointer or
  keyboard, MUST be reported as disabled to assistive technology, and MUST
  look muted. A busy button MUST show a spinner, keep its width, and announce
  "Working". Every disabled control (buttons, inputs, select triggers,
  textareas, switches, sliders, steppers, segmented options and tabs) MUST
  look muted with theme tokens: a `--surface-3` fill, a `--fg-subtle` label
  and icon and a `--line` border, with its text still at least 4.5:1 in both
  themes; no gradient, shadow or hover change; and a not-allowed pointer. It
  MUST keep showing its value or state (for example the switch knob's
  position, the slider's value, the selected tab or option).
- **FR-005**: The console MUST provide a chip (normal 22 px and small 18 px)
  with the default, voice, text, agent, warn, danger, ok, tool, draft and
  gating variants, an optional 12 px icon or 8 px dot, and text in every
  variant.
- **FR-006**: The console MUST provide a count badge with the default, live,
  warn, ok and draft variants, always carrying text.
- **FR-007**: The console MUST provide a status dot (default and live) that is
  hidden from assistive technology and placed only next to text that states
  the state.

**Selection controls**

- **FR-008**: The console MUST provide a segmented control that is a named
  group of toggle options, exactly one of which is reported as pressed;
  clicking an option or pressing Enter or Space on it selects it.
- **FR-009**: The console MUST provide tabs that follow the tab list, tab and
  tab panel pattern: a named tab list; Left, Right, Home and End move the
  selection and wrap; only the selected tab is in the Tab order; Tab moves into
  the selected panel; other panels are hidden.
- **FR-010**: The console MUST provide a switch (34×20 px, 14 px knob) that is
  reported as a switch with its checked state and its name, toggles on click
  and on Space, and can show "On" or "Off" text that follows its state. Its
  clickable area MUST be at least 24×24 px (FR-023) while the visible switch
  keeps the design's size.
- **FR-011**: The console MUST provide a slider with a voice or ok fill and a
  mono value label, operable by arrow keys (one step), Page Up and Page Down
  (ten steps), Home and End (minimum and maximum), dragging and clicking the
  track, and reporting its minimum, maximum, value and human-readable value
  text. A stored value between steps MUST show unchanged until the user
  interacts; from it, the arrow keys and Page keys MUST go to the first and
  the tenth step in the direction pressed, capped at the limit (Edge Cases).
- **FR-012**: The console MUST provide a stepper whose minus and plus buttons
  carry owner-supplied names, are disabled at the minimum and maximum, and
  whose new value is announced when it changes.
- **FR-013**: The console MUST provide a select trigger, styled as an input
  ending in a chevron icon, that opens a list of options operable with the
  arrow keys, Enter and Esc, and returns focus to the trigger on close.

**Fields**

- **FR-014**: The console MUST provide a field that ties its label to its
  control, can hold a chip and a right-aligned note in the label row, and links
  an optional hint (with an optional icon) to the control as its description.
- **FR-015**: A field with a byte limit MUST show "x of y bytes" with thousands
  separators, counting the UTF-8 bytes of the current content exactly as the
  server does, and update on every change while the user types.
- **FR-016**: A byte counter MUST use `--warn-ink` from the warning threshold,
  90% of the limit rounded up to a whole byte (User Story 2, scenario 3),
  through the limit itself, and `--danger-ink` over the limit; over the
  limit, the field MUST
  be marked invalid and "Too long by N bytes." MUST be announced once per
  crossing of the limit.
- **FR-017**: Byte counters MUST only inform: they MUST NOT truncate or block
  input, and the server remains the authority on limits.
- **FR-018**: The console MUST provide an input (optional leading icon) and a
  textarea (mono and prose variants, read-only or editable, growing to a
  maximum height and then scrolling, with line breaks kept).
- **FR-019**: An invalid field MUST show a `--danger` border and a
  `--danger-ink` message, and MUST be marked invalid for assistive technology
  with the message linked as its error description.

**Other**

- **FR-020**: The console MUST provide a key hint for keyboard shortcuts
  ("Ctrl K", "Enter", "Esc", "↑").
- **FR-021**: The console MUST provide one persistent polite status region per
  page for toasts, and a way for any page to show a toast that replaces the
  current one, hides after about 3.4 s, pauses while the pointer is over it
  and restarts the full 3.4 s when the pointer leaves (User Story 4, scenario
  4), is announced once, and never takes or moves focus.
- **FR-022**: Toasts MUST only confirm results that are also visible elsewhere
  on the page and MUST NOT be used for errors.

**Accessibility and themes**

- **FR-023**: Every control MUST meet WCAG 2.2 AA (constitution Principle
  XVII): a name, role and state for every control; full keyboard use without
  traps; visible focus; text at least 4.5:1 and identifying boundaries at
  least 3:1 in both themes; and pointer targets of at least 24×24 px.
- **FR-024**: A border that is the only cue identifying an input, select
  trigger, textarea, stepper, segmented control or switch MUST use the control
  border token from #117 (`--control-line`), which reaches 3:1; the design's
  `--line` stays on controls whose text identifies them (buttons, chips, key
  hints), on dividers, and on disabled controls (FR-004), which WCAG exempts
  from the 3:1 boundary rule.
- **FR-025**: With the reduced-motion preference, no control pings, slides or
  fades, and state changes are immediate.
- **FR-026**: In forced-colours mode, control boundaries, the switch state, the
  selected tab and segmented option, and focus stay visible.
- **FR-027**: Controls MUST use only design tokens; no control contains a
  literal colour (the #117 guard covers the new files).
- **FR-028**: Field contents MUST NOT be logged or sent to telemetry by the
  controls (Principle VII).

**Gallery, tests and documentation**

- **FR-029**: The browser-test fixture host (not the product) MUST serve a
  gallery with one "Actions and form controls" section, in its own file so
  that #124 and #128 can add theirs, that shows every control, variant and
  state of this feature grouped by control family with labelled states (User
  Story 5, scenario 4), in one theme at a time switched with the existing
  theme button, and ends with the three compositions of User Story 5,
  scenario 6, using sample data only.
- **FR-030**: Browser tests on the gallery MUST cover keyboard use, names,
  roles and states, the toast region, and multibyte byte counting, in both
  themes; unit tests MUST cover the byte count and the contrast pairs the
  controls add.
- **FR-031**: The maintained documentation MUST describe the controls, their
  variants and their keyboard behaviour (a "Components" section in the
  management frontend guide) and the gallery tests (testing guide).

**Integration with #124**

- **FR-032**: Until #124's shared icons, cards and tiles are merged, the
  controls' built-in icons (the gating chip's `i-shield`, the select
  trigger's `i-chev-d`, the spinner, and icons such as `i-play` and `i-stop`
  in the gallery) MUST come from the console's existing icon library, and the
  gallery's compositions MUST sit in plain gallery containers in place of
  cards and tiles. This feature MUST NOT build its own copy of the design
  icons, cards or tiles and MUST NOT wait for #124 before work begins.
  Whichever pull request merges second (#188 for #124 or #189 for this
  feature) MUST complete the switch to #124's shared icons, cards and tiles.

### Key Entities

- **Control variant**: a named look of a control (for example the danger
  button or the draft chip), defined only by design tokens.
- **Byte limit**: the maximum UTF-8 size of a field's content, supplied by the
  owner from the server's limits; the counter's warning threshold is 90% of
  it, rounded up to a whole byte.
- **Toast**: a short confirmation message; at most one is visible, and the
  newest replaces the current one.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of the controls, variants and states listed in this
  specification appear in the gallery in both themes, and the gallery shows
  all three compositions of User Story 5, scenario 6.
- **SC-002**: 100% of the gallery's enabled controls can be reached and
  operated with the keyboard alone and report a name, role and state, and
  100% of its disabled and busy examples can't be activated and report their
  state, as checked by the browser tests in both themes.
- **SC-003**: For a test set of ASCII, accented, CJK, emoji and line-break text,
  the counter matches the server's byte count in 100% of cases, and shows the
  warning and danger states at the same boundaries as the server's limit.
- **SC-004**: The counter updates within 100 ms of each keystroke.
- **SC-005**: 100% of control text pairs (disabled controls included) measure
  at least 4.5:1 and 100% of identifying boundaries of enabled controls at
  least 3:1 in both themes in the contrast check.
- **SC-006**: Each toast is announced exactly once by the status region, and
  focus stays where it was in 100% of toast tests.
- **SC-007**: With the reduced-motion preference, 0 animations or transitions
  run on any control.
- **SC-008**: The existing browser and unit tests keep passing.

## Assumptions

- The tokens, focus outline, reduced-motion and forced-colours rules of #117
  are in place; this feature adds tokens only through #117's mechanism and
  adds each new pair to its contrast check.
- The gallery lives in the test fixture host, with one registration line that
  #124 and #128 also use; each of those issues owns its own section file.
- Byte limits come from the server's existing limits
  (`services/default_prompts.py`); this feature adds no limit and changes no
  server behaviour, data, contract or infrastructure.
- "Illustrative data" chips are a prototype marker and are not built.
- Icons, cards and tiles come from #124, which is built in parallel and isn't
  merged yet; until it is, the controls use stand-ins from the console's
  existing icon library and the gallery uses plain containers, and whichever
  pull request merges second completes the switch (FR-032).
- This feature builds the controls and the gallery only; today's pages keep
  their current controls, and the `.caller-button` and `.caller-input` styles
  stay until the page issues adopt the new controls in their own v2
  redesigns.
- Out of scope (owned elsewhere): cards, page header, tiles, list rows, icons,
  tables, meters, timeline and audit rows, empty, loading and error states
  (#124); charts and waves (#128); the shell and account menu (#127); the
  command palette (#134); the Conversations filter chips (#133); voice cards
  and the sub-navigation (#137); the composer (#132); release steps (#154);
  node badges (#136).
- The constitution requires WCAG 2.2 AA (Principle XVII), which includes the
  issue's WCAG 2.1 AA criteria and adds the 24×24 px minimum target size and a
  non-dragging alternative for the slider.
