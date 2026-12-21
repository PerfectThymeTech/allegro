# Feature Specification: Distinct Console v2 stacked chart names

**Feature Branch**: `copilot/console-v2-distinguish-duplicate-series`

**Issue**: #288

**Created**: 2026-12-20

**Status**: Draft

**Track**: Compact. [#288](https://github.com/PerfectThymeTech/allegro/issues/288)
is a small, reversible correction to [#128, FR-003 and FR-004](../128-charts-audio-visuals/spec.md)
before product use. Only the existing synthetic gallery consumes the chart.

## Clarifications

### Session 2026-12-20

- Q: Keep the current legend and table layout? → A: [Q2: A](https://github.com/PerfectThymeTech/allegro/pull/293#issuecomment-7896975456). Keep Voice (solid) then Text (dashed), the accessible reading order Time, Voice, Text, Total, and the combined peak.

## User Scenarios & Testing

### User Story 1 - Identify each series by name (Priority: P1)

Today, two series named `Voice` produce identical legend entries and column
headings. A keyboard or screen-reader user must be able to match each name
to its counts without relying on colour or position.

**Regression cases first**: With otherwise valid counts, reproduce the defect
with `Voice` / `Voice` and ` Voice` / `Voice `. Both pairs must be rejected.
Then verify the valid `Voice` / `Text` pair once in the existing gallery.

## Requirements

### Functional Requirements

- **FR-001**: Reject names that match after trimming surrounding whitespace
  before rendering either the legend or the table. Treat them like blank
  names. Do not echo the input or invent replacements.
- **FR-002**: Compare trimmed names only for validation. Preserve valid names,
  counts and accessible reading order across the legend and keyboard-accessible table.
- **FR-003**: Preserve stacking order, solid and dashed line cues, row totals
  and the combined peak, including the existing rule for ties.

## Success Criteria

- **SC-001**: Both regression tests fail on the original chart and pass
  when it rejects the duplicate pair before either view renders.
- **SC-002**: The header legend reads **Voice** (solid), **Text** (dashed).
  Keyboard activation of **Show data** reveals and hides the named table
  with accessible headings **Time, Voice, Text, Total** in that order.
- **SC-003**: All 24 hours retain both counts and their sum. The dashed peak
  marker still identifies 101 at 16:00 (63 Voice + 38 Text).

## Scope and rollback

The Console v2 chart owner delivers the fix. Keep other shared behaviour and
existing checks intact. No real data, new dependencies, redesign, new gallery,
pilot or rollout. If valid charts regress, revert the correction. The first
consuming page owner must verify #288 before adoption (#176).
