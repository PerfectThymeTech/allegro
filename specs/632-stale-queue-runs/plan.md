# Implementation Plan: Old test runs of the merge queue stop by themselves

**Branch**: `copilot/fix-merge-queue-issue` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Summary

A new small workflow starts with each test run of the queue and stops the older runs of the
same pull request. The checked-in waiting time of the queue goes from 60 to 180 minutes,
and the guides are corrected.

Rationale: A workflow that GitHub always takes from main is the only place where a pull request can't change what is stopped, and it keeps the right to cancel out of the test workflow, as answered in Q1.

Checks: The new tests in `code/tools/tests/test_ci_policy.py` fail before the change and pass after it, `ci.py check`, the documentation check and Project checks pass, and the first rebuild of the queue after the merge shows SC-001.

Impact: Old runs of the queue end as cancelled or failed instead of going on. One workflow gets the right to cancel runs, and a wrong selection could stop a present group, whose pull request then leaves the queue.

Rollout: The new workflow works from the merge on, for the next run in the queue. The ruleset file changes nothing live, because the live value is already 180.

Success and failure checks: Success is an old run that holds no runner 5 minutes after the job has started. Failure is a red run of Queue cleanup, or a cancelled run although no newer run of its pull request exists.

Recovery: Disable the workflow Queue cleanup under Actions at once, then revert the commit. A pull request that was stopped by mistake goes back into the queue with Merge when ready.

Evidence: {"track":"high-risk","reason":"intentChanged, access, security","required":["spec","ledger","scope","expected outcome","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

GitHub Actions with Bash, `gh` and `jq`, which the runner already has, and pytest in
`code/tools`. No new action, dependency, secret or setting. No application code changes, and
`ci.yml` stays as it is.

## Design

### The workflow `.github/workflows/queue-cleanup.yml` (FR-001 to FR-006)

- **Start**: `workflow_run` for `Foundation CI`, type `requested`, only for branches
  `gh-readonly-queue/main/**`. GitHub takes this file from `main`, also when the pull
  request in the queue changes it.
- **One job**, `Stop old queue runs`, only if the run comes from `merge_group`. It alone has
  `actions: write`; the workflow itself has no permission. It has a limit of 5 minutes, one
  step, no checkout and no action.
- **The step** reads the pull request number from the branch of the new run, gets the 100
  newest queue runs of `ci.yml` and stops those that the
  [data model](data-model.md) calls old. The branch, commit, run number and workflow of the
  new run reach the script as environment variables, never as text inside it.
- **Errors**: a run that has already ended is no error. Any other failed request is shown,
  the remaining runs are still stopped, and the job ends red. It isn't a required check, so
  no pull request waits for it or fails because of it.

### Why no `force-cancel`

The normal request freed the runners on 30 December. In
[run 52757251027](https://github.com/PerfectThymeTech/allegro/actions/runs/52757251027),
every other job had stopped within seconds. Only `Project checks` was left: the one job in
`ci.yml` with `if: always()`. It waited until 13:35 for a runner without holding one, and
then ran for 2 seconds. So a second request would free almost nothing, and the guide gets a
sentence instead ([research](research.md)).

### Waiting time (FR-008)

`check_response_timeout_minutes` becomes 180 in `tooling/repo/rulesets/main.json`.
`docs/setup.md` names 180, and its Allegro note says why, so that an update of the harness
doesn't bring 60 back unseen. A test compares both files with 180.

### Guides (FR-009, FR-010)

| Guide | Change |
| --- | --- |
| `docs/process.md`, stage 9 | older runs of the queue stop by themselves; one can still show as running for some minutes; cancelled or failed is no fault there; runs of a pull request that left the queue go on |
| `docs/testing.md`, *Windows validation* | no separate step for the test of the failure handling, but `ci.py check` still starts it once |
| `docs/setup.md` | 180 minutes and the reason |
| `CHANGELOG.md`, *Unreleased* | the cleanup and the longer waiting time |

## Threats, failures and cost

| What could happen | What prevents or limits it |
| --- | --- |
| A pull request changes what is stopped | The file always comes from `main`, and no code of the pull request runs |
| A pull request renames another workflow to `Foundation CI` | Each workflow counts its own runs, so the step compares the ID of the workflow, not its name; nothing matches, and nothing is stopped |
| Somebody pushes a branch with a queue name | Only runs of the event `merge_group` count, on both sides |
| #6 stops the runs of #60 | The whole branch name must match, up to the commit at its end |
| A late job stops a newer run | Only lower run numbers count; they never change, so no second look is needed |
| GitHub leaves a field of a run empty | That run goes on |
| GitHub can't be reached, or the right is missing | Nothing is stopped, as today; the job ends red |
| All runners are busy | The job waits as well, and old runs go on until then |

An independent review of this design found the cases of the renamed workflow and the empty
field. Both are now in the data model and the tests.

**Cost**: one job of a few seconds per queue run. An old run holds up to about nine runners.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the only new right belongs to one job without foreign code. Threats are above.
- **III**: the guides change in the same pull request.
- **IX**: the tests are written first and seen to fail.
- **X**: Enhanced, because a permission changes. Threats, failures, cost and recovery are
  above. The owner of the pipeline and its security has to review the design before the
  approval, so the approval question asks for both.
- **XI, XIV**: a person approves before any change outside this directory. Separate agents
  review, and a person merges.
- **XIII**: `.github/` and `tooling/` are shared. They may change here because they are what
  this feature is about.
- **XV**: no new action or secret. Tests cover hostile and missing values.
- **XVI**: one step in one file, without a script file, action or service.
- Not affected: I, IV to VIII, XVII, XVIII. XII is retired.

## Project Structure

```text
.github/workflows/queue-cleanup.yml        # new
code/tools/tests/test_ci_policy.py         # tests
tooling/repo/rulesets/main.json            # 180 minutes
docs/process.md, docs/testing.md, docs/setup.md, CHANGELOG.md
```
