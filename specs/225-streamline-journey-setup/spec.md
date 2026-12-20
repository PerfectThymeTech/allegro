# Feature Specification: Run the in-process journey without unrelated setup

**Feature Branch**: `copilot/remove-repeated-source-checks`

**Issue**: #225

**Created**: 2026-12-18

**Status**: Draft

**Input**: [First merge only](https://github.com/PerfectThymeTech/allegro/issues/225): remove work the journey does not use, not validation.

## User Scenarios & Testing

### User Story 1 - Get the same journey result from a clean checkout (Priority: P1)

As a maintainer, I want the in-process check to prepare only its locked
dependencies and still tell me whether both applications work together.

**Why this priority**: Waiting for unrelated infrastructure and frontend setup
delays feedback and makes the journey depend on services it never exercises.

**Independent Test**: Start with no project environments, run the full journey,
then compare its cases, assertions and required checks with the current workflow.

**Acceptance Scenarios**:

1. **Given** a clean checkout and valid locks, **when** the journey runs,
   **then** all existing text, voice and recording cases execute without
   separate application development environments, Terraform or frontend setup.
2. **Given** missing, invalid or stale required inputs, **when** setup runs,
   **then** the job reports failure rather than changing locks or skipping tests.
3. **Given** a failed assertion, **when** the journey finishes, **then** the
   failure is visible and `Project checks` cannot pass.

### Edge Cases

A warm environment must not hide a broken lock. If a prerequisite cannot be
verified, fail visibly or restore full preparation. A skipped or missing
required result is not success.

## Requirements

### Functional Requirements

- **FR-001**: Trace the current journey and remove only setup proven unused by
  that job. Run the same complete test selection and assertions with locked dependencies.
- **FR-002**: Keep setup and test failures visible and blocking, including on a
  clean runner. Document how to reproduce the check and revert the change.
- **FR-003**: Preserve required job names, dependencies and failure handling,
  supported platforms, Windows-safe batching (#200), lock verification, source,
  deployment and release checks, scans and independent strict standalone and image audits.

## Success Criteria

### Measurable Outcomes

- **SC-001**: All current journey cases pass from a clean start with zero
  infrastructure or frontend setup steps and no lock changes.
- **SC-002**: Missing and invalid input probes and a deliberately failing
  check each return failure; restoring valid inputs restores success.
- **SC-003**: Comparing the required checks before and after shows no lost
  checks or dependencies. Maintainers can restore the previous setup without
  changing the journey or its assertions.

## Assumptions

This is a dedicated CI change. The main risk is an undeclared prerequisite
masked by previous preparation. Verify from clean project directories; roll
back by restoring the journey's pinned frontend runtime and full setup.
No new cache, check reuse, audit redesign, exception renewal, benchmarks or
timing targets. Timing comparisons belong to #232 after merge.
