# Feature Specification: Preserve timeouts during Windows process cleanup

**Feature Branch**: `marvinbuss-windows-timeout-cleanup`

**Created**: 2026-12-17

**Issue**: #271

**Status**: Draft

**Input**: [Windows cleanup failure](https://github.com/PerfectThymeTech/allegro/issues/271)

**Compact restoration.** Restores [FR-007, story 2 scenarios 3-4](../227-package-origin-guard/spec.md)
and its [owned-child shutdown guarantee](../227-package-origin-guard/plan.md).
The [existing nested timeout test](../../code/tools/tests/test_smoke.py)
already requires the original timeout. Only the handling of an already
exited process changes. No new permissions, data handling or commitments.

## User Scenarios & Testing

### User Story 1 - Diagnose the timed-out command (Priority: P1)

As a contributor, I need to see that my command timed out, not a misleading
failure to stop a process that already exited.

**Why this priority**: The race also interrupts required output checks.

**Independent Test**: Time out an owned command and force it to disappear
between the final observation that it is running and the fallback stop.

**Acceptance Scenarios**:

1. **Given** the forced race on Windows, **when** remaining cleanup succeeds,
   **then** the caller receives the original timeout, not an exit error.
2. **Given** a genuine stop, wait, output or privacy failure, **when** cleanup
   runs, **then** the failure remains visible without disclosing child output.
3. **Given** a nested command, **when** the outer command times out,
   **then** owned workers stop before workspace disposal, unrelated processes
   remain untouched and ownership handles close.

### Edge Cases

A child already known to have exited needs no fallback. A still-running
child still requires termination. Neither case permits skipping output checks.

## Requirements

### Functional Requirements

- **FR-001**: Only an already-gone result from the fallback stop is benign.
  Preserve the original timeout if cleanup otherwise succeeds.
- **FR-002**: Keep bounded reaping and reader completion, privacy enforcement,
  handle closure and descendant isolation. Never turn a real failure into success.

## Success Criteria

### Measurable Outcomes

- **SC-001**: The deterministic race fails before correction and returns the
  same timeout afterward, with one bounded wait and completed output checks.
- **SC-002**: Every injected genuine failure surfaces. Existing nested and
  ordinary cleanup cases pass on Windows and Linux without retries, longer
  limits, leaked workers or interference with unrelated listeners.

## Assumptions

The separate workspace-copy observation is unexplained. Profiling, workspace
creation, workflow policy, dependencies and operational actions are out of scope.
