# Tasks: Old test runs of the merge queue stop by themselves

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md)

Each task is one commit and one push. Observed results go to the ledger history.
The commands are in [quickstart.md](quickstart.md).

## Phase 1: The runners work for the present queue (US1)

**Independent test**: the step stops exactly the old runs of a mixed list.

- [ ] T001 [US1] Reproduce `FR-001` with `code/tools/tests/test_ci_policy.py::test_queue_cleanup_stops_only_older_runs_of_the_same_pull_request`; expected failure: `.github/workflows/queue-cleanup.yml` doesn't exist; fix task T002
  Run the real step with a `gh` function that answers from a list and records the requests.
  Three tests, each seen to fail for this reason:
  - **Selection** (`FR-001` to `FR-003`, `FR-007`): one list with old waiting and running
    runs, #6 and #60, a newer run, the same commit, `main`, a run of the pull request itself,
    a run started by hand, an ended run, a wrong branch name, and one run each without
    branch, commit, number, state, event and workflow. Only the old ones are stopped. A wrong
    branch of the new run stops nothing and fails. A new run of another workflow with the same
    name and a higher number stops nothing.
  - **Errors** (`FR-004`): a run that ended meanwhile is no error. Another failed request
    fails the job, and the other old runs are still stopped. If the list can't be read,
    nothing is stopped and the job fails.
  - **Rights** (`FR-001`, `FR-005`, `FR-006`): the trigger names `Foundation CI`, `requested`
    and the queue branches of `main`, and the job runs only for `merge_group`. Its name isn't
    a required check in `tooling/repo/rulesets/main.json`. Only the one job has
    `actions: write`, without any `uses` and without an expression inside the script. No job
    of `ci.yml` has `actions: write`.
- [ ] T002 [US1] Fix `FR-001` in `.github/workflows/queue-cleanup.yml`; rerun `code/tools/tests/test_ci_policy.py::test_queue_cleanup_stops_only_older_runs_of_the_same_pull_request`
  Add the workflow as the plan describes.
  Check: all of `test_ci_policy.py` and `ci.py check` pass.

## Phase 2: The longer waiting time stays (US2)

**Independent test**: the ruleset file and the guide both say 180.

- [ ] T003 [US2] Set 180 minutes in `tooling/repo/rulesets/main.json` and `docs/setup.md` (`FR-008`)
  First add a test to `code/tools/tests/test_ci_policy.py` that expects 180 in both files,
  and see it fail with 60.
  Check: the test, `verify_docs.py` and the tests in `tooling/tests` pass.

## Phase 3: Correct guides (US1, US3)

**Independent test**: read both chapters.

- [ ] T004 [US3] Correct `docs/testing.md`, `docs/process.md` and `CHANGELOG.md` as listed in the plan (`FR-009`, `FR-010`)
  Check: `verify_docs.py` passes, and no text in `docs/` says that nothing starts the test
  of the failure handling on Windows.

## Order

T001, T002, T003, T004, one after the other: the first three share a test file. T001 and
T002 alone already solve the main problem. SC-001 and SC-002 can only be seen after the
merge; quickstart.md says how.
