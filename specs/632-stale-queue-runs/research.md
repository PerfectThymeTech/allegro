# Research

- **Decision**: start with `workflow_run`, type `requested`, and filter by branch.
  - **Rationale**: GitHub takes such a workflow from the default branch and lets it filter
    by the branch of the first run
    ([documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run)).
    Other public repositories stop their old queue runs with the same trigger, for example
    [pleiad](https://github.com/OzEngineJP/pleiad/blob/5c705e9da8fe6c6a6b2c7546c2ac32c33b28ef10/.github/workflows/merge-queue-cleanup.yml).
  - **Alternatives**: a job in `ci.yml` was rejected in Q1. A workflow with the trigger
    `merge_group` would come from the pull request's version. A `concurrency` group can't cut
    the commit out of the branch name.
  - **Not proven here**: the trigger can't be tried before the file is on `main`.
- **Decision**: no `force-cancel`.
  - **Rationale**: no step of `ci.yml` uses `always()`, and only one job does:
    `Project checks`. The other jobs use `!cancelled()` or no condition, so a normal request
    stops them. In
    [run 52757251027](https://github.com/PerfectThymeTech/allegro/actions/runs/52757251027),
    all waiting jobs ended at 13:22:54 and the last running one at 13:23:10.
    `Project checks` then waited for a runner from 13:23:11 to 13:35:24 without holding one.
  - **Alternative**: a second request after some time. The job would have to wait on a
    runner for that, to save a job of 2 seconds. GitHub recommends it only for runs that
    don't react.
  - `if: always()` stays: the required check must report a result also when another job
    failed or was stopped, and `test_ci_policy.py` requires it.
- **Decision**: no change to the 🔔 that says why the queue removed a pull request.
  - **Rationale**: it looks only at the commit of the last removal, and only if the queue
    names a failed check or the time limit as the reason. A stopped run of a replaced group
    has another commit.
- **Decision**: read only the 100 newest queue runs (agent decision Q5).
  - **Rationale**: 53 queue runs were counted on the busy 30 December, so 100 cover more
    than a busy day. An older run that still goes on would be missed, and go on as today.
  - **Alternative**: read all pages. The list only grows (304 on 30 December), and each new
    run already looks again.
- **Decision**: compare the ID of the workflow, not only its name.
  - **Rationale**: `workflow_run` matches by name, and each workflow counts its own runs. A
    late event of a renamed workflow with a higher count could otherwise make a present run
    look old.
- **Decision**: a script inside the workflow, not a file.
  - **Rationale**: a file would need a checkout. The tests can run the step directly, as
    `test_ci_policy.py` already does for `Project checks`. A trial of the step outside the
    repository, with invented runs, chose exactly the old ones.
