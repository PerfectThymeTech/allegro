# Tasks: Native checks don't repeat what is already tested

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md)

Each task is one commit and one push. Observed results go to the ledger history.
The commands are in [quickstart.md](quickstart.md).

## Phase 1: No second run on `main`, and no wrong skip (US1, US3)

**Independent test**: the real conditions and the real check of the results, for each event.

- [X] T001 [US1] Reproduce `FR-001` with `code/tools/tests/test_ci_policy.py::test_native_checks_are_skipped_only_on_main_after_the_queue`; expected failure: the job `native` has no condition, so it also runs for a push with `code=false`; fix task T002
  The test evaluates the real condition of the job for each event with `true`, `false` and no
  value (`FR-002`, `FR-004`, `FR-005`), and requires `needs: changes`.
  In `test_project_checks_accepts_only_allowed_skips`, a push with `code=false` and a skipped
  `native` now passes; this case fails too until T002. Skipped, failed, cancelled and missing
  stay failures in every other case, also if `Changed files` failed (`FR-006`).
- [X] T002 [US1] Fix `FR-001` in `.github/workflows/ci.yml`; rerun `code/tools/tests/test_ci_policy.py::test_native_checks_are_skipped_only_on_main_after_the_queue`
  Add `needs` and the condition to `native`, and change the check of the results in
  `Project checks` as the plan describes. In the same commit, correct the comments in `ci.yml`
  and the tests in `test_ci_policy.py` and `code/tools/tests/test_static_checks.py` that forbid
  any condition on `native`. They then require exactly this one.
  Check: both test files and `ci.py check` pass.

## Phase 2: A short run for a change of specs (US2)

**Independent test**: compare the steps for such a change with the list in `FR-003`.

- [X] T003 [US2] Add `check-specs` to `code/tools/scripts/ci.py` (`FR-003`)
  First add the tests and see them fail because the command doesn't exist. In
  `code/tools/tests/test_static_checks.py`: only files below `specs/` go to `pre-commit`, the
  two test files run, and a failed check or an empty list of files fails. In
  `code/tools/tests/test_ci_policy.py`: the list of test files is complete.
  Check: both test files, `ci.py check-specs` and `ci.py check` pass. With a renamed
  `application-settings.md`, `check-specs` fails (quickstart.md).
- [X] T004 [US2] Use `check-specs` in `.github/workflows/ci.yml` (`FR-003`, `FR-004`, `FR-005`, `FR-007`)
  First add a test to `code/tools/tests/test_ci_policy.py` that evaluates the real conditions
  of the steps for each case in the data model, and see it fail because every step always runs.
  It requires exactly one of the complete and the short steps wherever the job runs, and no
  condition on the other steps. Then add the step and the conditions. In the same commit,
  `test_draft_predictions_cannot_route_or_skip_validation`, which forbids a condition on any
  step, allows exactly these four and stays strict for all others. In
  `code/tools/tests/test_static_checks.py`, the Windows steps are compared without the
  conditions of `native`.
  Check: both test files and `ci.py check` pass. `windows-validation.yml` is unchanged.

## Phase 3: Correct guides (US1, US2)

**Independent test**: read both chapters.

- [ ] T005 [US2] Correct `docs/testing.md`, `docs/setup.md` and `CHANGELOG.md` as listed in the plan (`FR-009`)
  Check: `verify_docs.py` passes, and no guide says any more that the native checks always run
  or are never skipped.

## Order

T001, T002, T003, T004, T005, one after the other: they share the test files, and T004 needs
the command of T003. T001 and T002 alone already solve the case on `main`. SC-001 can only be
seen after the merge, and SC-002 in a pull request; quickstart.md says how.
