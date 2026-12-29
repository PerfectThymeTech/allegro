# Implementation Plan: A stopped worker no longer fails the Windows validation

**Branch**: `copilot/fix-windows-validation-failure` | **Date**: 2026-12-29 | **Spec**: [#344](spec.md)

## Summary

The worker check reads the process state once and expects a zombie. Windows has
no such state, so the check passes there only if the process has already
disappeared. On Windows it now waits for that, for at most five seconds.

Rationale: The cleanup ends when Windows reports no active process in the job; only the check afterwards expects more than Windows promises at that moment, so only the check changes.

Checks: The new regression test fails before the fix and passes after it on Linux; test_smoke.py and ci.py check pass; a manual Windows validation run passes the four cases of the worker check.

Evidence: {"track":"lightweight","reason":"Internal repair of one documented requirement","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 in `code/tools`, tested with pytest and psutil 7.2.2. No new
dependency, setting or document. The cleanup in `code/tools/scripts/ci.py` stays
as it is.

## Design

- **Check** (FR-001 to FR-003): the new file `code/tools/tests/process_checks.py`
  has one function, `assert_stopped(process)`. On Windows it calls
  `process.wait(timeout=5)`, which also waits until the process is no longer
  listed and raises `TimeoutExpired` at the limit. Elsewhere it expects a zombie,
  as today. A process that is already gone passes on both.
- **Both tests** (FR-004): `test_owned_command_reaps_workers_before_disposal` and
  `test_outer_timeout_reaps_nested_editor_group_before_disposal` call that
  function in place of the same two lines. Nothing else in them changes.
- **Regression test** (SC-001): it runs the Windows branch on every system with a
  stand-in for the process, once with a wait that succeeds and once with one that
  reaches the limit.

The check is in its own file for one reason: the gates accept a repair only if the
same test file fails before the fix and passes after it. A fix inside
`test_smoke.py` would change that file.

| Alternative | Why not |
| --- | --- |
| Change the two lines inside the test | The failure can't be shown on Linux, and the gates can't accept the evidence |
| Repeat or skip the test on Windows | The issue rules it out, and it would hide a surviving worker |
| Let the cleanup wait until the process is no longer listed | Slows every command for something that only the test looks at; needed only if a worker really survives |

## Constitution Check

Checked before and after the design.

- **IX**: the regression test comes first and fails without the fix.
- **X, XI**: Compact fits, because this is a small, reversible change to a test
  without Enhanced risks. Nothing is built before the approval.
- **XIII, XIV**: only this feature's files and two test files change. Separate
  agents review the change, and a person merges it.
- **XVI**: one function in one file, needed for the evidence above.
- Not affected: I to VIII, XV, XVII, XVIII. No maintained document describes this
  check.

## Known limits

- The stand-in proves the rule, not the behavior of Windows. The Windows run does
  that, but the failure depends on timing, so one green run is strong evidence
  and no proof. The nightly runs afterwards add to it.
- The complete Windows run can still end red or cancelled for other reasons: the
  runs of 26 and 28 December reached the 55-minute limit in a later step. The
  result of the step "Check source and tooling regressions" counts here.

## Rollback

Revert the pull request.
