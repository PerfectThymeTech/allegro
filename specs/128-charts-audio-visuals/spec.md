# Feature Specification: Console v2 charts and audio visuals

**Feature Branch**: `copilot/feature-console-v2-charts-audio-visuals`

**Issue**: #128 (Console v2, #176)

**Created**: 2026-12-18

**Status**: Draft

**Input**: Give page owners reusable visuals that communicate the same facts
with or without colour, motion or sight. Demonstrate them together in the
existing fixture gallery before connecting any product page or audio source.

## Clarifications

### Session 2026-12-18

- Q: Where should the traffic peak and legend appear? → A: [Option A](https://github.com/PerfectThymeTech/allegro/pull/283#issuecomment-7849929610): label the combined voice and text peak directly on the stacked chart, with the legend in the header.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Read traffic and routing (Priority: P1)

**Why this priority**: Operators need to distinguish changes in traffic from
changes in the share of conversations routed to each destination.

**Independent test**: Compare the gallery trends and percentage rows with
the source values, then reach **Show data** by keyboard.

1. Given the busiest hour has 63 voice and 38 text conversations at 16:00,
   the header legend identifies both bands and the label on the top line
   and the data table show 101 at 16:00, not the value at “now”.
2. Given a flat series and two routing shares, the line stays level and
   each bar shows its own label and exact percentage.

### User Story 2 - Locate latency (Priority: P1)

**Why this priority**: Editors need to tell a missed target from work that
overlaps another step.

**Independent test**: Read the target, trace and sequence without colour.

1. Against 2.0 s, 1.9 s and 2.0 s meet the target; 2.6 s is marked over.
2. A 290 ms tool call within 560 ms of reasoning is indented inside that
   interval. It does not extend an 850 ms turn to 1,140 ms.
3. Consecutive phases of 0.35, 0.84 and 0.41 s read in that order and total
   1.6 s, even if the first and last share a colour.

### User Story 3 - Find coverage gaps and disagreement (Priority: P1)

**Why this priority**: Quality owners need to distinguish a missing case from
a difference between a judge and a person.

**Independent test**: Navigate each table by row and column headers.

1. A zero count identifies the scenario and source with no cases.
2. For counts of 27 and 2 in the first row, 1 and 10 in the second, the
   agreeing cells are 27 and 10; the other two indicate disagreement.

### User Story 4 - Recognise clips and activity (Priority: P1)

**Why this priority**: Testers need a stable clip shape and a way to tell
recorded audio from current voice or typing activity.

**Independent test**: Compare repeat renderings of a clip and read each
activity with motion disabled.

1. The same peaks produce the same ordered bars beside the duration in
   regular and compact presentations, without playing audio.
2. Static waves and fully visible dots still have distinct activity text.
   A screen reader hears the meaning once, not individual bars or dots.

### Edge Cases

- A zero-only series must not break the scale. A tied peak identifies an
  actual maximum; a peak at either edge remains readable.
- An instantaneous step keeps its zero duration and place in the trace.
  A zero count is not missing data.
- Reject invalid or excessive clip peaks without exposing their values.
  Never substitute random bars for missing measurements.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Show all visuals in one fixture-only gallery section. Use
  synthetic data, the shared design tokens and the existing meter and target
  marker. Owners supply data, labels and units; sample content is not built in.
- **FR-002**: Fit each filled sparkline to its series range and available
  space. Provide a trend summary unless surrounding text already conveys
  both value and change, in which case hide the redundant graphic from readers.
- **FR-003**: Stack the second series above the first (text above voice for
  traffic). Match distinct line or pattern cues to the legend in the chart
  header. On the combined top line, mark the busiest hour with a dashed
  vertical line and label its total and time directly on the chart. Show
  labelled axes and a rounded ceiling above the maximum. Give the image an
  owner-supplied accessible name.
- **FR-004**: A keyboard-operable **Show data** disclosure with visible focus
  must reveal and hide a named table of all times, both counts and their
  totals, with row and column headers, outside the image.
- **FR-005**: Show proportional percentage bars with labels and numeric
  values. Name each percentile meter group and explain the common target
  marker. Show actual values and mark strictly higher values visibly and
  accessibly as over target. State any warning in text, not just in colour.
- **FR-006**: Present the heatmap and 2×2 confusion matrix as named tables
  with row and column headers. Tint coverage by count; show zero as a dashed,
  untinted gap with “No cases yet” in accessible text and a tooltip. Label
  agreement on the diagonal and disagreement elsewhere, including non-colour cues.
- **FR-007**: Present the waterfall as ordered, labelled intervals on one
  time scale with nested rows indented, durations and supplied starts in text,
  and a separate elapsed total. Show the sequence bar as proportional
  segments with visible boundaries or patterns, an ordered name-and-duration
  legend and the summed duration.
- **FR-008**: Draw one deterministic waveform bar per supplied clip peak beside
  a readable duration. Accept at most 120 finite peaks between 0 and 1 inclusive.
  Peaks inherit the audio's access, retention and deletion rules. Never log
  them, including on errors, or create an independent stored copy.
- **FR-009**: Pair a live wave and typing dots with explicit activity text.
  Hide decorative clip bars, waves and dots from assistive technology.
  Under reduced motion nothing animates; the activity remains legible.
- **FR-010**: Meet WCAG 2.2 AA in both themes. Convey no fact by colour
  alone. Adapt to theme and width changes without reload, new data or loss
  of focus. Debounce resize redraws and fit the chart to its actual container
  without clipping labels.

### Key Entities

- **Observation**: an ordered time and series values; totals and peaks refer
  to the same observations as the table.
- **Measurement**: a labelled percentage, a percentile and its target, a
  count at a row/column intersection, or a timed step with optional nesting.
- **Clip and activity**: clip duration and ordered normalised amplitudes, or
  a current activity label. Neither is an audio stream.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For 24 paired observations, all 24 table rows match the input
  and sums; keyboard and screen-reader users can identify the same peak as
  sighted users and close the table without leaving the chart.
- **SC-002**: All boundary examples above give the expected trends, percentages,
  target states, cell meanings, interval order and totals without hue cues.
- **SC-003**: The 66-peak clip repeats exactly; 120 valid peaks are accepted,
  121 or out-of-range values are rejected and no peaks appear in logs.
- **SC-004**: In both themes, text reaches 4.5:1 and meaningful graphics
  3:1 against their actual backgrounds. The gallery remains responsive with
  the representative chart and clip through resizing and theme changes,
  with zero reloads and no animation when reduced motion is requested.

## Assumptions

- **Standard track**: several reusable visuals share accessibility and
  correctness risks. This reversible gallery increment handles synthetic
  inputs only, changes no permission or live data path and adds no product
  entry point. Revert the gallery addition and components to roll back.
- #117 supplies themes and #124 supplies meters and layout. No new KPI
  cards, production screens, hover exploration, peak extraction, playback,
  live data, telemetry, device lab or performance baseline are required.
- Use focused calculation and failure cases plus shared gallery checks, not
  pixel matches. The component owner may refine polish after merge. Each
  consuming page owner verifies real data, layout, privacy and accessibility
  in that page's PR before release. Correctness and accessibility here are
  not deferred.
