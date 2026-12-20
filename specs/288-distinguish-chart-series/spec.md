# Feature Specification: Distinct Console v2 stacked chart names

**Feature Branch**: `copilot/console-v2-distinguish-duplicate-series`

**Issue**: #288

**Created**: 2026-12-20

**Status**: Draft

**Input**: [#288](https://github.com/PerfectThymeTech/allegro/issues/288) restores
the link between the legend and accessible data in [#128, FR-003 and FR-004](../128-charts-audio-visuals/spec.md).
Today, supplying two different counts under the same nonblank name repeats
that name in both the legend and table. A reader cannot tell which count is which.

## User Scenarios & Testing

### User Story 1 - Identify each series by name (Priority: P1)

As a reader using the keyboard or a screen reader, I need the same two
distinct names in the legend and table so I can attribute each value without
seeing a colour or remembering a column position.

**Why this priority**: Readers could report a count for the wrong series
even when the total is correct.

**Independent Test**: Try the two duplicate pairs below with otherwise valid
synthetic counts, then compare the gallery legend with the table using only the keyboard.

**Acceptance Scenarios**:

1. **Given** `Voice` and `Voice` with different line styles, **when** the owner
   supplies the pair, **then** neither view presents two series called `Voice`.
2. **Given** ` Voice` and `Voice `, **when** the owner supplies the pair,
   **then** the same duplicate rule applies.
3. **Given** the **Voice and text** gallery chart, **when** I focus **Show data**
   and press Enter, **then** the table headings read **Time, Voice, Text, Total**.
   The legend lists **Voice** (solid) then **Text** (dashed). At 16:00 I can
   identify 63 Voice and 38 Text, matching the marked peak of 101.

### Edge Cases

- A blank or whitespace-only name remains invalid.
- Equal counts do not make distinct names ambiguous. Tied combined peaks
  still select the first maximum unless the owner selects another tied maximum.

## Requirements

### Functional Requirements

- **FR-001**: The stacked chart and its legend MUST treat names that match
  after ignoring surrounding whitespace as duplicates. They MUST reject
  the pair without echoing input or use distinct owner-approved names in
  both views. Never invent names from colours or positions.
- **FR-002**: For valid pairs, the legend and keyboard-accessible **Show data**
  table MUST retain the supplied names, order and association with counts.
- **FR-003**: The chart MUST preserve the solid lower and dashed upper line
  cues and matching keys, each row's sum, and the dashed combined peak marker
  with its time and total.

### Key Entities

- **Series**: An owner-named set of counts, one per time. The second series
  stacks above the first; the total is their sum, not a third series.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Neither duplicate example produces an ambiguous legend or table.
- **SC-002**: Both gallery legend names match the corresponding accessible
  column headings in order. The keyboard reveals and hides the named table.
- **SC-003**: All 24 hourly rows retain both counts and the correct sum;
  the peak remains 101 at 16:00 and both line styles match their keys.

## Assumptions

- **Compact track**: This reversible pre-product correction uses synthetic
  gallery data only. No new dependency, customer data, audio, product page,
  rollout or accessibility deferral is in scope.
- The Console v2 chart owner is accountable. The first consuming page owner
  must verify #288 before adoption. If valid charts regress, revert the change
  and keep product adoption blocked until the checks pass.
