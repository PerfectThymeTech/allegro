# Feature Specification: Test Lab turn trace

**Feature Branch**: `copilot/add-turn-trace-feature`

**Issue**: #141 · Parent #176

**Created**: 2026-12-26

**Status**: Draft

**Input**: Show the timing of each turn in Test Lab of Console v2: a row of chips
under the caller's message, and the steps of one turn in the **Trace** tab.

Today a tester sees only the replies. Why an answer was slow, which agents took
part and which tools ran is visible only in the logs. The runtime already sends
these facts after a turn ([#125](../125-turn-timing-telemetry/spec.md)), but the
page shows nothing yet.

```sdd-scope
{
  "repair": false,
  "expected": "In Console v2 a tester sees for each turn which agents and tools took part, how long each step took and how much of the limits was used, without any content being added, stored or logged.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers in Console v2 see new chips and a filled Trace tab."},
    "intentChanged": {"value": "yes", "fact": "Until now the timing event was accepted and not shown, and the Trace tab was empty."},
    "interaction": {"value": "yes", "fact": "New chips in the conversation, a Trace tab with content, and selecting a turn."},
    "interface": {"value": "no", "fact": "The turn.timing event of #125 is used unchanged. No endpoint, permit or message changes."},
    "data": {"value": "no", "fact": "Timings live only in the open page, for the turns the conversation shows."},
    "access": {"value": "no", "fact": "Roles stay the same. Names go only to editors, who can already see them in the configuration."},
    "security": {"value": "no", "fact": "No authentication, permit or validation rule changes. The event is validated as #125 defined."},
    "privacy": {"value": "yes", "fact": "Agent and tool names must reach editors only, and nothing said, no tool argument and no result may appear in the trace."},
    "breaking": {"value": "no", "fact": "Console v2 is off everywhere and the legacy test page stays unchanged."},
    "destructive": {"value": "no", "fact": "No stored data is changed or removed."},
    "irreversible": {"value": "no", "fact": "Only the page changes, and the change can be reverted."}
  }
}
```

## Clarifications

### Session 2026-12-26

Source: [reply to P141-C1](https://github.com/PerfectThymeTech/allegro/pull/409#issuecomment-8105377682), decided by Copilot under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from his account. These aren't his
personal decisions.

- Q1: Is the layout of round 1 the right reading of the images? → A: Yes. One turn
  at a time, in the order below. The voice part appears only for a voice turn.
  (FR-001, FR-004, FR-005, FR-006)
- Q2: Can this feature go without a new diagram in the docs? → A: Yes. Describe the
  trace in text and link to the existing diagrams. (FR-010)
- Q3: While the newest turn has no timing yet, should the tab keep showing the turn
  before it? → A: Yes, until the timing of the newest one arrives. (FR-007, FR-008)
- Q4: Should every turn get a small **Show trace** button that selects it? → A: Yes,
  on every ended turn, also without timing. It opens the Trace tab. (FR-007, FR-012)

The same reply also decided: if the numbers of an event don't fit together, the
turn is shown as one without timing. (FR-008)

- Q5: When does a text turn count as ended without timing? → A: When its reply is
  complete, because two messages can wait at once. Timing that still arrives later
  is shown. (FR-008) (agent decision Q5)
- Q6: What happens when the caller interrupts, or when an event has no turn? → A: The
  interrupting words start a new message, so both turns keep their own chips. A
  voice event without a waiting turn is ignored. (FR-008) (agent decision Q6)

Visual decision: Q1 A, one turn at a time, read from top to bottom: heading with **Show last turn**, agents as a path, one bar per phase, total, time and model steps used, and for voice the split of the time to first audio. The longest bar shows where the time went.

Diagram decision: not required

Acceptance scenarios: US1 1-8, US2 1-7 and US3 1-5 below are new cases.

## User Scenarios & Testing *(mandatory)*

A **turn** is one caller message or sentence and the answer to it. The greeting
and the goodbye aren't turns.

### User Story 1 - See at once how a turn went (Priority: P1)

Under each caller message, chips show who took over, which tools ran and how fast
the answer came.

**Why this priority**: A wrong handover or a slow tool is noticed without
opening anything.

**Independent Test**: Hold a text and a voice conversation with a handover and a
tool call, and compare the chips with the timing the runtime sent.

1. **Given** a turn with timing, **when** it arrives, **then** chips between the
   caller's message and the reply show, in order, each handover
   ("Routing → Billing Desk"), each tool call with its duration, and the time
   until the answer.
2. **Given** a refused handover or a failed tool call, **when** its chip shows,
   **then** the chip says so in words.
3. **Given** a voice turn, **when** its last chip shows, **then** it reads for
   example "Audible 1.6 s".
4. **Given** a voice turn slower than 2.0 s, **when** its last chip shows,
   **then** color and words mark it as above the target.
5. **Given** an estimated value, **when** it shows, **then** it says "about".
6. **Given** a text turn, **when** its last chip shows, **then** it reads for
   example "Reply in 0.9 s", without a target.
7. **Given** the caller spoke again before the answer started, **when** the last
   chip shows, **then** it says "Interrupted" and no time.
8. **Given** a turn without timing, **when** it ends, **then** it has no chips.

### User Story 2 - See where the time went (Priority: P1)

The **Trace** tab shows one turn step by step, with its limits.

**Why this priority**: It explains a slow answer and shows a turn that is close
to failing.

**Independent Test**: Open the tab for a delegated text turn, a delegated voice
turn and a voice turn the voice model answered itself.

1. **Given** a turn with timing, **when** the tab shows it, **then** it shows
   voice or text, the agents the turn passed through, every phase with start and
   duration as a bar, and the total.
2. **Given** a turn handed to the agents, **when** the tab shows it, **then** it
   also shows the time and the model steps used with their limits, for example
   "0.9 s of 20 s" and "2 of 8".
3. **Given** a voice turn, **when** the tab shows it, **then** it splits the time
   to first audio into "End of turn", "Agents" and "Speech starts". Without the
   agents it says that the voice model answered itself.
4. **Given** an interrupted turn, **when** the tab shows it, **then** it says
   "Interrupted", shows the phases that happened, and no total.
5. **Given** a turn without timing, **when** the tab shows it, **then** it says
   "Timing isn't available for this turn."
6. **Given** no turn yet, **when** the tab is open, **then** it says what it will
   show.
7. **Given** a newest turn whose timing hasn't arrived, **when** the tab follows the
   last turn, **then** it keeps showing the turn before it. If the newest turn ends
   without timing, the tab shows it as in 5.

### User Story 3 - Look at an earlier turn safely (Priority: P1)

The tester picks an earlier turn, and names are shown only to editors.

**Why this priority**: The slow turn is often not the last one, and the page must
not widen access to the configuration.

**Independent Test**: Select an earlier turn while a new one arrives, once as an
editor and once as a tester without that role.

1. **Given** several ended turns, **when** the tester uses **Show trace** on an
   earlier one with the mouse or the keyboard, **then** the Trace tab opens and shows
   it, the conversation marks it, and the focus stays on the button.
2. **Given** a selected earlier turn, **when** a new turn arrives, **then** the
   selection stays, and **Show last turn** goes back.
3. **Given** a tester without the editor role, or a missing name, **when** chips
   and tab show, **then** they read "Agent" and "Tool", and the server sends that
   tester no names. Editors see the names.
4. **Given** a cleared or new session, **when** the conversation empties, **then**
   all timings and the selection are gone from the page.
5. **Given** a screen reader, **when** chips arrive, **then** they don't interrupt
   the reply being read, and chips, phases, limits and the split are readable as
   text.

### Edge Cases

- Timing for a voice turn the voice model answered itself arrives only when the
  caller speaks again or the test ends. Its chips then appear in that turn's
  place, not at the end of the conversation.
- The runtime shortened a long list of steps: the tab says that some steps aren't
  shown.
- The numbers of an event don't fit together, for example a step that ends after the
  total: the turn is shown as one without timing.
- An event of an earlier session changes nothing.
- The caller interrupts and goes on speaking at once: the new words are a new
  message below the interrupted turn's chips.
- Two text messages wait at once: each gets its own timing.
- A used value above its limit fills the bar and still shows the real numbers.
- A phase of 0 ms is listed with "0 ms".
- A revision published during a session doesn't change the names shown.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 - Chips**: Each turn with timing MUST show chips between the caller's
  message and the reply, aligned with the reply: handovers, then tool calls with their duration, then the
  time until the answer. Refused handovers and failed tool calls MUST say so in
  words. Chips MUST NOT contain values from tool calls.
- **FR-002 - Time until the answer**: Voice MUST read "Audible" and count from the
  end of the caller's sentence to the first audio. Text MUST read "Reply in". An
  estimated time MUST say "about". An interrupted turn MUST say "Interrupted" and
  no time.
- **FR-003 - Target**: A voice time above 2.0 s MUST be marked by color and in
  words. The target MUST be one value that #149 can reuse. Text has no target.
- **FR-004 - Trace tab**: The tab MUST show one turn at a time, from top to bottom:
  voice or text, the agents in order, every phase with start and duration as a bar
  with tools indented under their agent, the total, the limits (FR-005) and the
  split (FR-006).
- **FR-005 - Limits**: For a turn handed to the agents, the tab MUST show used and
  allowed time and model steps, both taken from the event.
- **FR-006 - Split**: For a voice turn, the tab MUST split the time to first audio
  into "End of turn", "Agents" and "Speech starts", or say that the voice model
  answered itself.
- **FR-007 - Selecting a turn**: Every ended turn MUST have a **Show trace**
  button, also without timing. It selects the turn and opens the Trace tab. Until
  the tester selects one, the tab MUST show the last turn whose timing arrived or
  that ended without timing. The conversation MUST mark the
  selected turn. New turns MUST NOT change the selection. **Show last turn** MUST
  return to following the last turn.
- **FR-008 - No timing**: A turn without timing MUST have no chips, and the tab
  MUST say "Timing isn't available for this turn." A turn ends without timing when it
  fails, when a text reply is complete, when the next voice turn starts or when the
  test ends. Timing that arrives later for a text turn MUST still be shown. Any other
  event without a waiting turn MUST be ignored. An event whose numbers don't fit
  together MUST count as no timing. With no turn yet, the tab MUST say what it will
  show.
- **FR-009 - Names**: Editors MUST see agent and tool names from the revision the
  session runs on. Testers without the editor role MUST NOT receive them. They,
  and anyone when a name is missing, MUST see "Agent" and "Tool".
- **FR-010 - Source and lifetime**: The trace MUST use only the validated timing
  event of #125 and MUST NOT measure in the browser. Timings MUST be kept only for
  the turns the conversation shows, and MUST go when it is cleared or a new
  session starts.
- **FR-011 - Privacy**: The trace MUST hold only ids, names, durations, counts and
  outcomes. It MUST NOT add storage or log events.
- **FR-012 - Use**: Everything MUST work with the keyboard, a screen reader, both
  themes, narrow screens and reduced motion. Color MUST NOT be the only signal,
  and new chips MUST NOT interrupt the reply being read.
- **FR-013 - Off**: Console v2 MUST stay switched off everywhere, and the legacy
  test page MUST stay unchanged.

### Key Entities

- **Turn timing**: the facts of one turn, as defined by the
  [contract of #125](../125-turn-timing-telemetry/contracts/turn-timing.md).
- **Selected turn**: the earlier turn the tester picked, or none while the tab
  follows the last turn.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In all tests, the order, names, durations and outcomes in chips and
  tab equal those in the timing event.
- **SC-002**: Every tested voice turn above 2.0 s is marked in words, and none at
  or below 2.0 s is.
- **SC-003**: A tester can select any ended turn, and go back
  to the last one, with the keyboard alone.
- **SC-004**: A tester without the editor role receives no agent or tool name.
- **SC-005**: After clearing or starting a new session, the page holds no timing.
- **SC-006**: The legacy test page behaves as before in all its existing tests.

## Assumptions

- #346 and #125 are merged. If #142 (names in the conversation) isn't merged when
  building starts, this issue adds the name lookup and #142 reuses it.
- 2.0 s exactly is within the target.
- The limits show numbers and a bar. No extra warning level is added, because none
  is defined.
- "Model steps" is the label for steps, as in the issue text. The image says
  "Model and tool steps", but the event counts model steps.

## Out of Scope

- Measuring and sending the timing (#125), storing it (#350), steps while a turn
  is still running, and values from tool calls.
- A target for text, judges, replay and compare (#159), and the timeline of stored
  conversations (#143).
- Switching Console v2 on (#297).
