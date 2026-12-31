# Feature Specification: Native checks don't repeat what is already tested

**Issue**: [#655](https://github.com/PerfectThymeTech/allegro/issues/655)

**Observed behavior**: `Native checks` runs completely on `main` right after the merge queue
has passed the identical commit, and completely for a push to a pull request that changes
only `specs/`. On 30 December 2026 this used about 550 runner minutes, while runners were
scarce.

**Expected behavior**: On `main` after the queue, `Native checks` is skipped like the other
jobs. When only `specs/` changed in a pull request, it runs only the steps that read
`specs/`. In every other case it runs completely.

```sdd-scope
{
  "repair": false,
  "expected": "Native checks is skipped on main when the merge queue has passed the identical commit, runs only the steps that read specs when a pull request changed nothing else, and runs completely in every other case.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Maintainers see a skipped or shorter Native checks job; the applications do not change."},
    "intentChanged": {"value": "yes", "fact": "Pull request 515 kept Native checks running in every case on purpose, and FR-009 of spec 226 asks for the complete suite on every push to main."},
    "interaction": {"value": "no", "fact": "No user interface is involved."},
    "interface": {"value": "no", "fact": "No API, command or name of a required check changes."},
    "data": {"value": "no", "fact": "No stored data is involved."},
    "access": {"value": "no", "fact": "No job gets a new permission."},
    "security": {"value": "yes", "fact": "Project checks is required for merging, so a skip accepted in a wrong case would let untested code pass; the secret scan is one of the affected steps."},
    "privacy": {"value": "no", "fact": "Only names of changed files and results of earlier runs are read, as today."},
    "breaking": {"value": "no", "fact": "The required checks keep their names, and the merge queue still runs Native checks completely."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or stopped."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the complete runs."}
  }
}
```

**Feature Branch**: `copilot/fix-native-checks-issue`
**Created**: 2026-12-30
**Status**: Draft
**Input**: "Native checks run again on main and for changes of specs only"
Acceptance scenarios: skipped on `main` after the queue, complete on a direct push, only the steps that read `specs/` for a change of specs only, complete when in doubt, and a wrong skip fails `Project checks`

## What was observed

From the issue, for 30 December 2026:

| Case | Runs | Runner minutes |
| --- | --- | --- |
| Push to `main` right after the queue | 26 | 280 |
| Push that changes only `specs/` | 30, of which 18 were cancelled | 272 |

Where the time goes, in
[one complete run on `main`](https://github.com/PerfectThymeTech/allegro/actions/runs/52863071486/job/163649251530)
of 11.9 minutes:

| Step | Seconds | Reads `specs/` |
| --- | --- | --- |
| Set up the tools and the environments | 77 | needed by the others |
| `ci.py check`: whitespace, secret scan, publication guard | about 37 | yes |
| `ci.py check`: lint, types, modules, Terraform, structure | about 67 | no |
| `ci.py check`: tests of the tools | 101 | two of the test files |
| Prepare the frontend and Chromium | 14 | needed by the document check |
| Tests of the management console | 195 | no |
| Test of the failure handling | 12 | no |
| Document check | 206 | yes |
| Comparison of the contract | under 1 | yes |

## Clarifications

### Session 2026-12-30

- Q1: What does `Native checks` run if a pull request changed only `specs/`? → Only what reads
  `specs/`: whitespace, secret scan, publication guard, the two test files of the tools that
  read it, the document check and the comparison of the contract ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/658#issuecomment-8238519714))
- Q2: May `main` stop saving the package cache that new pull requests start with? → Yes. After
  a change of a `uv.lock`, each pull request downloads the packages itself the first time and
  then uses its own cache ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/658#issuecomment-8238519714))
- Q3: How much shorter must the short run be? → At most 7 minutes, because Q1 expects about 5.6
  of 11.9 minutes and runners differ (agent decision Q3)
- Q4: What if the job that finds the changed files fails? → Without an answer from it, everything
  runs. `Project checks` fails in any case (agent decision Q4)
- Q5: Does a cancelled run make the next one complete? → Only if its commit changed files outside
  `specs/`. The comparison goes back to the last commit that passed, as today (agent decision Q5)
- Q7: Is every new test that reads `specs/` noticed? → Only if it names a path there. The merge
  queue runs the others (agent decision Q7)

## User Scenarios & Testing

### User Story 1 - No second run on `main` (Priority: P1)

As a maintainer, I want `main` not to repeat what the queue has just passed, so that the
runners are free for waiting pull requests.

**Independent Test**: Run the real conditions and the real check of the results with each
event and each combination of results. After the merge, look at the next push to `main`.

**Acceptance Scenarios**:

1. **Given** a push to `main` whose commit the merge queue has passed, **When** CI runs,
   **Then** `Native checks` is skipped and `Project checks` is green.
2. **Given** a direct push to `main` without a queue run, **When** CI runs, **Then**
   everything runs.

### User Story 2 - A short run for a change of specs (Priority: P1)

As an author, I want a push that changes only `specs/` to run only the checks that can find
something in it, so that I get the result sooner.

**Independent Test**: Compare the steps that run for a change of specs only with the list of
checks that read `specs/`.

**Acceptance Scenarios**:

1. **Given** a pull request whose newest state changes only files below `specs/`, **When** CI
   runs, **Then** only the preparation and the checks that read `specs/` run.
2. **Given** such a change with a secret, a broken link or a contract that no longer matches,
   **When** CI runs, **Then** `Native checks` and `Project checks` fail.
3. **Given** a pull request that also changes another file since its last green run, **When**
   CI runs, **Then** everything runs.

### User Story 3 - A wrong skip never passes (Priority: P1)

As a maintainer, I want `Project checks` to stay strict, so that untested code can't merge.

**Independent Test**: Give the check of the results a skipped, failed and cancelled
`Native checks` for every event.

**Acceptance Scenarios**:

1. **Given** a pull request with other changes, or a run in the merge queue, **When**
   `Native checks` is skipped, **Then** `Project checks` fails.
2. **Given** the information about the changed files is missing, **When** CI runs, **Then**
   everything runs.

### Edge Cases

- The queue run of the commit failed, was cancelled or can't be read: everything runs on `main`.
- The CI run of a commit that changed files outside `specs/` was cancelled or failed: the next
  push runs everything, also if it changes only `specs/`. If the cancelled commit changed only
  `specs/`, the next such push gets the short run, because the last commit that passed counts.
- A run started by hand: everything runs.
- A new test of the tools names a path below `specs/` but is missing in the list of FR-003: the
  tests of the CI policy fail. A test that finds its files without naming a path isn't noticed
  there, but the merge queue runs it before the merge.
- A `uv.lock` changed on `main`: the next run of each pull request downloads the packages
  itself. This makes the preparation slower once and changes no result.
- The job that finds the changed files fails without an answer: everything runs. `Project checks`
  fails whenever this job fails, as today.

## Requirements

### Functional Requirements

- **FR-001**: On a push to `main` whose identical commit the merge queue has passed,
  `Native checks` MUST be skipped and `Project checks` MUST be green if everything else is.
- **FR-002**: On any other push to `main`, in the merge queue and in a run started by hand,
  `Native checks` MUST run completely.
- **FR-003**: In a pull request, if only files below `specs/` changed compared with the base
  or with the last commit that passed the whole workflow, `Native checks` MUST run the
  preparation and these checks, which are all that read `specs/`, and nothing else:
  - the whitespace check, the secret scan and the publication guard
  - the tests of the tools that read a file below `specs/`: today those of the application
    settings and of the Terraform structure
  - the document check
  - the comparison of the published contract with its approved source
- **FR-004**: In every other pull request, `Native checks` MUST run completely.
- **FR-005**: If the information about the changed files is missing, everything MUST run.
- **FR-006**: `Project checks` MUST accept a skipped `Native checks` only in the case of
  FR-001. In the case of FR-003 the job runs, so it MUST succeed. A failed or cancelled
  `Native checks` MUST never pass.
- **FR-007**: The shorter run of FR-003 MUST NOT count for the merge queue as a test of the code.
- **FR-008**: The tests of the CI policy MUST cover each case above.
- **FR-009**: `docs/testing.md` and `docs/setup.md` MUST say when `Native checks` is skipped
  or shorter, and where a new check that reads `specs/` belongs.

### Replaced rule

This spec replaces **FR-009** of [spec 226](../226-ci-delivery-latency/spec.md) for
`Native checks` in two cases: a push to `main` that the queue has passed, and a pull request
that changed only `specs/`. FR-011 there no longer applies to a `Native checks` that FR-001
skips. The files of spec 226 stay unchanged.

### Not part of this change

- The harness checks and the framework's own workflows
- The time that the complete run takes, and the tests in it

## Success Criteria

- **SC-001**: On the first push to `main` after a queue run, `Native checks` uses no runner.
- **SC-002**: `Native checks` for a change of specs only takes at most 7 minutes on the runner,
  instead of about 12.
- **SC-003**: No case in the tests of the CI policy accepts a skipped `Native checks` outside
  FR-001.

## Assumptions

- **The queue stays the complete test.** It always runs `Native checks` completely, so every
  commit on `main` that came through the queue has passed all of it.
- **The rule for "only `specs/` changed" stays as it is.** The other jobs already use it.

Visual decision: nothing visual is added; only text in existing guides changes
Diagram decision: not required
