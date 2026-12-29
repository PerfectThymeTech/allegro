# Feature Specification: A stopped worker no longer fails the Windows validation

**Issue**: [#344](https://github.com/PerfectThymeTech/allegro/issues/344)

**Observed behavior**: On Windows, the check that a command's worker was stopped
sometimes fails although the worker was stopped. The validation run ends there,
so problems in its later steps stay hidden.

**Expected behavior**: The check passes whenever the worker was really stopped,
and fails when a worker survives.

```sdd-scope
{
  "repair": true,
  "expected": "The check of a command's worker passes on Windows when the worker was stopped, even if Windows still lists it for a moment, and fails when the worker survives.",
  "source": {
    "kind": "spec",
    "revision": "4ad90a1b48e5c0033089176bd205b80fab3c650e",
    "reference": "specs/271-windows-timeout-cleanup/spec.md#FR-002",
    "authority": "Approved and merged spec of issue 271: workers are reaped within a limit and a real failure never becomes a success. Its SC-002 requires the ordinary cleanup cases to pass on Windows and Linux."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only a check in the tests of the development tools changes."},
    "intentChanged": {"value": "no", "fact": "Spec 271 already requires these cases to pass on Windows and real failures to surface."},
    "interaction": {"value": "no", "fact": "No user interface is involved."},
    "interface": {"value": "no", "fact": "No API, command or contract changes."},
    "data": {"value": "no", "fact": "No stored data is involved."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The cleanup and its isolation of processes stay as they are."},
    "privacy": {"value": "no", "fact": "Nothing new is recorded or printed."},
    "breaking": {"value": "no", "fact": "Linux and the cleanup behave as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous check."}
  }
}
```

**Feature Branch**: `copilot/fix-windows-validation-failure` | **Created**: 2026-12-29 | **Status**: Draft

**Input**: "[Bug]: Windows validation fails because a stopped worker still counts as running"

**Restores**: FR-002 of [`specs/271-windows-timeout-cleanup`](../271-windows-timeout-cleanup/spec.md),
as its SC-002 measures it.

## Clarifications

### Session 2026-12-29

- Q: Should the test of nested editor workers, which has the same weak spot, use
  the same check? → A: Yes, as part of the approval
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/541#issuecomment-8179607314)).

## User Scenarios & Testing

### User Story 1 - Trust the Windows result (Priority: P1)

As a maintainer, I want the Windows validation to fail only for real problems,
so that I see what its later steps find.

**Independent Test**: Check a stopped worker that is still listed, and one that
survives.

**Acceptance Scenarios**:

1. **Given** a stopped worker that Windows still lists for a moment, **When**
   the check runs, **Then** it waits and passes.
2. **Given** a worker that is still there after the limit, **When** the check
   runs on Windows, **Then** it fails.
3. **Given** Linux, **When** the check runs, **Then** it decides as before.

## Requirements

### Functional Requirements

- **FR-001**: On Windows, the check MUST wait at most five seconds for the worker
  to disappear, and accept a worker that is already gone.
- **FR-002**: A worker that is still there after that MUST fail the check.
- **FR-003**: The check on Linux, the cleanup and its own time limits MUST stay
  as they are. No case may be repeated or skipped.
- **FR-004**: The test of nested editor workers MUST use the same check.

## Success Criteria

### Measurable Outcomes

- **SC-001**: A regression test covers scenarios 1 and 2 on every system. It
  fails without the correction and passes with it.
- **SC-002**: In a manual Windows validation run of the branch, all four cases of
  the worker check pass in the step "Check source and tooling regressions".

## Assumptions

- That Windows lists a stopped process for a moment is the likely cause, not a
  proven one. If a worker is still there after five seconds in the Windows run,
  the cleanup itself is wrong. Its fix then needs a changed design and a new
  approval.
- Out of scope: other tests, and the 55-minute limit that stopped the Windows
  runs of 26 and 28 December.
