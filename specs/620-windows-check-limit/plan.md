# Implementation Plan: The nightly Windows check finishes and shows real faults

**Branch**: `copilot/fix-windows-nightly-check-timeout` | **Date**: 2026-12-30 | **Spec**: [#620](spec.md)

## Summary

Remove five steps from the Windows workflow and limit its tests to the console tests
without a browser. Remove one word from the triggers of `ci.yml`. Change the static
tests first, so that they fail for both reasons, and then correct three guides
and one line of the changelog.

Rationale: The remaining three parts are the ones issue 620 names, and each one is a step that the Ubuntu job already runs, so the existing test can compare them word for word.

Checks: The changed tests in `code/tools/tests/test_static_checks.py` fail before the fix and pass after it, `ci.py check` and Project checks pass, and one Windows run started by hand is green at least 10 minutes before its limit.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

GitHub Actions on `windows-2022`, and pytest in `code/tools`. No new dependency,
action, permission, secret or setting. No application code changes.

## Design

- **`windows-validation.yml`** (FR-001 to FR-003): the setup steps, `ci.py prepare` and
  `ci.py check` stay. After them comes the step of the Ubuntu job `native` with
  `ci.py test --only management-core`, copied with its name. `frontend`, the complete
  `test`, the test of the failure handling, the documentation and the audit go.
  Schedule, names, permissions and the 55-minute limit stay.
- **No `frontend` step**: the console tests without a browser passed without it
  ([research](research.md)).
- **`ci.yml`** (FR-006, FR-007): `ready_for_review` goes from the types of
  `pull_request`. The comment that says the Windows workflow runs all steps of the
  three jobs is corrected. No job changes.
- **`test_static_checks.py`** (FR-004): the two tests of the triggers expect the three
  remaining types. The test of the Windows workflow expects the three parts. The
  comparison with `ci.yml` requires that every Windows step equals a step of
  `native`, in the same order. It keeps checking that the three Ubuntu jobs share
  their setup, which the old comparison did as well.
- **Guides** (FR-005, FR-008):

  | Guide | Correction |
  | --- | --- |
  | `docs/testing.md`, *Candidate identity* | CI doesn't start on *ready*; the result of the last commit counts |
  | `docs/testing.md`, *Offline management comparison* | the nightly check no longer supplies a complete Windows run |
  | `docs/testing.md`, *Windows validation* and *Reassessment and rollback* | what runs, what no longer does, and a new issue only after somebody has looked at the failure; no pointer to #232 for results |
  | `docs/process.md`, stage 8 | *Ready* starts the two reviews and `SDD gates`, not the other checks |
  | `docs/development-setup.md` | the nightly check runs a part of the checks, not the same suite |
  | `CHANGELOG.md`, *Unreleased* | the nightly check no longer runs "the full native suite" |

| Alternative | Why not |
| --- | --- |
| Split the parts into jobs side by side | Finishes too, but uses more runner time for parts that the issue leaves out |
| Raise the limit | Costs more every night and keeps what can't differ |
| Skip CI on *ready* with a condition in each job | A test forbids it, and skipped checks could hide a red result |

## Constitution Check

Checked before and after the design; no violations.

- **II, XV**: permissions stay read-only and actions stay pinned. The secret scan and
  the audit still run on Ubuntu for each commit.
- **III**: the guides change with the workflows.
- **IX**: the changed tests are seen to fail before the fix. Nothing required on
  Ubuntu becomes weaker.
- **X, XI, XIV**: a person approves before any change outside this directory. Separate
  agents review, and a person merges.
- **XIII**: the workflows are shared files. They may change here because they are what
  this feature is about.
- **XVI**: steps are removed and nothing new is added.
- Not affected: I, IV, V, VI, VII, VIII, XVII, XVIII.

## Project Structure

```text
.github/workflows/windows-validation.yml, .github/workflows/ci.yml
code/tools/tests/test_static_checks.py
docs/testing.md, docs/process.md, docs/development-setup.md, CHANGELOG.md
```

## Rollback

Revert the commits. The nightly check then runs all parts again, and CI starts on
*ready* again. No data or setting needs to be restored.
