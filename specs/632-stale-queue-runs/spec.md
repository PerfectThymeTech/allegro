# Feature Specification: Old test runs of the merge queue stop by themselves

**Issue**: [#632](https://github.com/PerfectThymeTech/allegro/issues/632)

**Observed behavior**: When the merge queue is rebuilt, it starts new test runs, but the
runs of the old groups go on. They hold the shared runners, so the tests of the present
groups wait. On 30 December 2026 this removed
[#594](https://github.com/PerfectThymeTech/allegro/pull/594) and
[#610](https://github.com/PerfectThymeTech/allegro/pull/610) from the queue, although no
test had failed.

**Expected behavior**: A new run for a pull request in the queue stops the older runs of
the same pull request there. Nothing stops a run of a present group or of `main`.

```sdd-scope
{
  "repair": false,
  "expected": "When a new test run starts for a pull request in the merge queue, the older runs of the same pull request in the queue stop by themselves, and no run of a present group or of main is stopped.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Maintainers see old runs of the queue end as cancelled or failed; the applications do not change."},
    "intentChanged": {"value": "yes", "fact": "FR-009 of spec 226 forbids cancelling any run of a merge group, and issue 632 asks for exactly that when the group is replaced."},
    "interaction": {"value": "no", "fact": "No user interface is involved."},
    "interface": {"value": "no", "fact": "No API, command or name of a required check changes."},
    "data": {"value": "no", "fact": "No stored data is involved."},
    "access": {"value": "yes", "fact": "One job gets the permission to cancel workflow runs, which the test workflow does not have today."},
    "security": {"value": "yes", "fact": "Whoever controls that job can stop runs of required checks, so it must be limited to old runs of the queue."},
    "privacy": {"value": "no", "fact": "Only run numbers, branch names and commits are read, which are already visible in the repository."},
    "breaking": {"value": "no", "fact": "The required checks keep their names and pass conditions."},
    "destructive": {"value": "no", "fact": "Only runs whose result nobody can use any more are stopped; a run can be started again."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-merge-queue-issue`
**Created**: 2026-12-30
**Status**: Draft
**Input**: "The merge queue drops pull requests because old test runs block the runners"
Acceptance scenarios: older runs of the same pull request stop, present groups and `main` stay untouched, the longer waiting time is kept, and the Windows guide is correct

## What was observed

From the runs of the test workflow in the queue on 30 December 2026, up to 17:02 UTC:

| Fact | Number |
| --- | --- |
| Runs in the queue | 53 |
| Runs that ended as cancelled, by hand or by GitHub | 23 |
| Of these, a newer run of the same pull request started while they still ran | 16 |
| Of these, there was no newer run at that time | 7 |

- The longest of the 7 is
  [a run of #610](https://github.com/PerfectThymeTech/allegro/actions/runs/52756310076).
  It ended 4 minutes after #610 was removed from the queue.
- The name of a queue branch doesn't always tell old from new. #594 had two runs on the
  same branch name with different commits
  ([12:04](https://github.com/PerfectThymeTech/allegro/actions/runs/52746232239),
  [13:07](https://github.com/PerfectThymeTech/allegro/actions/runs/52756305612)).
- The waiting time of the queue has been 180 minutes instead of 60 since 14:09 UTC
  ([comment by @marvinbuss](https://github.com/PerfectThymeTech/allegro/issues/632)).
  The checked-in ruleset still says 60.

## Clarifications

### Session 2026-12-30

- Q1: May old runs of the queue be stopped although FR-009 of spec 226 forbids it? → Yes,
  from a separate small workflow that always uses the version on `main`. This spec
  replaces FR-009 only for old runs of the queue
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/637#issuecomment-8228756481))
- Q2: Change the waiting time in the checked-in ruleset and the guide here? → Yes, both
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/637#issuecomment-8228756481))
- Q3: Also stop runs of a pull request that left the queue? → No, only when a newer run of
  the same pull request starts
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/637#issuecomment-8228756481))
- Q4: What counts as stopped, if a run still shows as running after the request? → That it
  holds no runner any more. Its last job may still wait for one; no second, forced
  request (agent decision Q4)

## User Scenarios & Testing

### User Story 1 - The runners work for the present queue (Priority: P1)

As a maintainer, I want old runs of the queue to stop by themselves, so that the present
groups get runners and I don't have to cancel runs by hand.

**Independent Test**: Give the selection a list of runs with old, present and unrelated
ones, and compare which it stops. After the merge, watch the next rebuild of the queue.

**Acceptance Scenarios**:

1. **Given** a pull request with a run in the queue, **When** the queue is rebuilt and a
   new run starts for it, **Then** its older runs in the queue stop.
2. **Given** runs of other pull requests in the queue, of `main`, of a pull request
   outside the queue or started by hand, **When** that happens, **Then** they go on.
3. **Given** an older run whose cleanup starts late, **When** a newer run of the same
   pull request exists, **Then** the newer run goes on.
4. **Given** the old runs can't be read or stopped, **When** the tests of the present
   group pass, **Then** the pull request still merges.

### User Story 2 - The longer waiting time stays (Priority: P2)

As a maintainer, I want the checked-in setting to match the real one, so that running the
setup again doesn't bring the 60 minutes back.

**Independent Test**: Compare the checked-in ruleset, the guide and the live ruleset.

**Acceptance Scenarios**:

1. **Given** a busy day, **When** the tests of a pull request still run after 60 minutes,
   **Then** it stays in the queue.
2. **Given** the checked-in ruleset, **When** a maintainer applies it again, **Then** the
   waiting time is still 180 minutes.

### User Story 3 - A correct guide about Windows (Priority: P3)

As a contributor, I want the guide to say what really runs on Windows, so that I can
trust its list of gaps.

**Independent Test**: Read the chapter *Windows validation* of `docs/testing.md`.

**Acceptance Scenarios**:

1. **Given** the guide, **When** a contributor reads about the test of the failure
   handling, **Then** it says that Windows has no separate step for it, but that the tests
   of the tools in `ci.py check` still start it once.

### Edge Cases

- Pull requests 6 and 60 are both in the queue: a run of one never stops the other's.
- An old run ends while it is being stopped: this is no error.
- An old run is still waiting for a runner: it stops too.
- Two rebuilds follow each other quickly: only the newest run of each pull request stays.
- It isn't certain that a run is older or belongs to the same pull request: it goes on.

## Requirements

### Functional Requirements

- **FR-001**: When a test run starts for a pull request in the merge queue, the older test
  runs of the same pull request in the queue that are waiting or running MUST be stopped
  without a person. The version on `main` MUST decide what is stopped, never the version
  of a pull request.
- **FR-002**: A run MUST be stopped only if it is proven to be a run of the queue, for
  exactly the same pull request, for another commit, and older than the new run. Without
  this proof it MUST go on.
- **FR-003**: Runs of present groups, of `main`, of pull requests outside the queue and
  runs started by hand MUST NOT be stopped.
- **FR-004**: If stopping fails, no required check may fail or wait because of it. The
  failure MUST be visible in the log.
- **FR-005**: Only the one job that stops runs may get the permission for it, and it MUST
  NOT run code of the pull request.
- **FR-006**: The required checks MUST keep their names and pass conditions.
- **FR-007**: Runs of a pull request that left the queue and has no newer run MUST go on.
  A maintainer can still stop them by hand.
- **FR-008**: The checked-in ruleset and the setup guide MUST name the waiting time of
  180 minutes, and the guide MUST say why.
- **FR-009**: `docs/testing.md` MUST say that the test of the failure handling has no
  separate step on Windows, but that the tests of the tools in `ci.py check` still start
  it once.
- **FR-010**: The guide to the queue MUST say that older runs stop by themselves, that
  such a run can still show as running for some minutes, because its short last job waits
  for a runner, and that ending as cancelled or failed is no fault.

### Replaced rule

This spec replaces **FR-009** of [spec 226](../226-ci-delivery-latency/spec.md), and
scenario 3 of its User Story 2, **only for old runs of the merge queue**: an older run that
FR-002 proves to be replaced may be stopped. Everything else there stays:

- Runs of present groups, of other pull requests, of `main` and runs started by hand are
  never stopped.
- `Foundation CI` itself still can't cancel anything.

The files of spec 226 stay unchanged.

## Success Criteria

- **SC-001**: In the first rebuild of the queue after the merge, 5 minutes after the job
  that stops old runs has started, no older run of the same pull request holds a runner.
  Only its last job, `Project checks`, may still wait for one and then run for a few seconds.
- **SC-002**: No run of a present group or of `main` is stopped by this change.
- **SC-003**: The live ruleset, the checked-in ruleset and the guide name the same
  waiting time.

## Assumptions

- **Only the test workflow counts** (`Foundation CI`). It holds about nine runners per
  run. `SDD gates` also runs in the queue, but is short.
- **A pull request has only one present group.** So an older run of the same pull request
  belongs to a group that no longer exists.
- **The job that stops runs also needs a runner.** On a full day it can wait for one.
  The number of runners isn't changed here.
- **It can't be tried before the merge** in a real queue. Tests in the repository prove
  the selection of the runs.

Visual decision: nothing visual is added; only text in existing guides changes
Diagram decision: not required
