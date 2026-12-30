# Tasks: The nightly Windows check finishes and shows real faults

**Input**: [spec.md](spec.md), [plan.md](plan.md)

Each task is one commit and one push. Observed results go to the ledger history.
The commands are in [quickstart.md](quickstart.md).

## Phase 1: A Windows result every morning (US1)

**Independent test**: the static tests pass, and a run started by hand is green.

- [X] T001 [US1] Reproduce `FR-001` (`specs/222-faster-mermaid-validation/spec.md#FR-013`) with `code/tools/tests/test_static_checks.py::test_windows_validation_is_independent_and_runs_only_what_can_differ`; expected failure: the workflow still has the steps `frontend`, the complete `test`, `verify_failure_gate.py`, `verify_docs.py` and `audit_dependencies.py`; fix task T002
  Rename the existing test of the Windows workflow and shorten its list to
  preparation, checks and `test --only management-core`. In
  `test_native_ci_collects_complete_apps_docs_and_no_live_endurance`, require that
  every Windows step equals a step of `native` in the same order, and keep checking
  that the three Ubuntu jobs share their setup (`FR-004`).
  Check: exactly these two tests fail, because of the extra steps.
- [X] T002 [US1] Fix `FR-001` (`specs/222-faster-mermaid-validation/spec.md#FR-013`) in `.github/workflows/windows-validation.yml`; rerun `code/tools/tests/test_static_checks.py::test_windows_validation_is_independent_and_runs_only_what_can_differ`
  Remove the five steps, add the step of `native` for the console tests without a
  browser, and correct the comments about shared steps there and in
  `.github/workflows/ci.yml` (`FR-002`, `FR-003`).
  Check: all of `test_static_checks.py` and `ci.py check` pass.

## Phase 2: No repeated CI (US3)

**Independent test**: the static tests of the triggers pass.

- [X] T003 [US3] Remove `ready_for_review` from `.github/workflows/ci.yml` (`FR-006`, `FR-007`)
  First change `test_workflow_has_unprivileged_native_jobs` and
  `test_candidate_history_is_required_even_for_drafts_and_dispatch` in
  `code/tools/tests/test_static_checks.py` to expect exactly `opened`, `synchronize`
  and `reopened`, and see both fail.
  Check: both tests pass afterwards, and so does `ci.py check`.

## Phase 3: Instructions that lead somewhere (US2)

**Independent test**: read the guides and follow their links.

- [X] T004 [US2] Correct `docs/testing.md`, `docs/process.md`, `docs/development-setup.md` and `CHANGELOG.md` as listed in the plan (`FR-005`, `FR-008`)
  Check: `verify_docs.py` passes in Project checks. A search of `docs/` and
  `CHANGELOG.md` finds no text that says CI starts on *ready*, that the full suite runs on
  Windows, or that sends a Windows failure to issue #232.

## Phase 4: Proof on Windows (US1)

- [X] T005 [US1] Confirm one green run of `.github/workflows/windows-validation.yml` on this branch (`SC-001`, `SC-002`)
  A maintainer starts it after T004 is pushed; the agent can't start workflows.
  Check: the run tested the commit with the final workflow, is green and took less
  than 45 minutes. Its link and duration go to the ledger history.

## Order

T001, T002, T003, T004, T005, one after the other: they share files, and the run
needs the final workflow. T001 and T002 alone already give a result every morning.
