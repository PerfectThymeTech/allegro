# Feature Specification: The nightly Windows check finishes and shows real faults

**Issue**: [#620](https://github.com/PerfectThymeTech/allegro/issues/620)

**Observed behavior**: The nightly Windows check runs every part one after the
other and needs more than its 55 minutes. It failed or was cancelled in all 12
nights from 18 to 29 December, so faults that exist only on Windows stay unseen.
Its instructions also send people to an issue that is closed.

**Expected behavior**: The nightly check runs only what can differ on Windows,
finishes within its limit, and is green when nothing is wrong.

```sdd-scope
{
  "repair": true,
  "expected": "The nightly Windows check runs preparation, the checks and the console tests without a browser, finishes within its limit, and one run started by hand is green.",
  "source": {
    "kind": "spec",
    "revision": "commit:c55097730a74ef184be53b5e8f7d8c9c5f47b077",
    "reference": "specs/222-faster-mermaid-validation/spec.md#FR-013",
    "authority": "Approved spec of issue 222: Windows stays a separate check that runs nightly and on demand. A run that never finishes gives no result, so this is not met."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Maintainers see a shorter nightly run and no new CI run on ready; the applications do not change."},
    "intentChanged": {"value": "yes", "fact": "The nightly run covers less than its guide describes, and issue 620 drops the fresh run on ready that FR-009 and FR-010 of spec 226 require, which the maintainer confirmed."},
    "interaction": {"value": "no", "fact": "No user interface is involved."},
    "interface": {"value": "no", "fact": "No API, command, setting or name of a check changes."},
    "data": {"value": "no", "fact": "No stored data is involved."},
    "access": {"value": "no", "fact": "Sign-in, roles and the permissions of the workflows stay as they are."},
    "security": {"value": "no", "fact": "Every required check, including the scans for secrets and vulnerable packages, still runs on Ubuntu for each new commit and in the merge queue."},
    "privacy": {"value": "no", "fact": "Nothing new is recorded or printed."},
    "breaking": {"value": "no", "fact": "The required checks keep their names and pass conditions."},
    "destructive": {"value": "no", "fact": "Nothing is deleted except steps of a nightly run."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous runs."}
  }
}
```

**Feature Branch**: `copilot/fix-windows-nightly-check-timeout`
**Created**: 2026-12-30
**Status**: Draft
**Input**: "The nightly Windows check can't finish within its time limit"
Acceptance scenarios: a shorter nightly Windows check, no pointer to a closed issue, no repeated CI when a pull request becomes ready

## What was observed

| Run | Preparation and checks | Runtime tests | Console tests, with a browser | Result |
| --- | --- | --- | --- | --- |
| [25 December, by hand](https://github.com/PerfectThymeTech/allegro/actions/runs/51841801296) | about 10 minutes | 3 minutes | 17 minutes | green after 41 minutes |
| [29 December, nightly](https://github.com/PerfectThymeTech/allegro/actions/runs/52491133919) | about 13 minutes | 19 minutes | more than 22 minutes, not finished | cancelled at 55 minutes |
| [30 December, nightly](https://github.com/PerfectThymeTech/allegro/actions/runs/52719328995) | about 12 minutes | 21 minutes, one failed | never started | red |

How long the console tests take on Windows *without* a browser hasn't been measured.

## Clarifications

### Session 2026-12-30

- Q: May marking a pull request ready stop starting CI again, although spec 226
  requires that fresh run? → A: Yes, remove it
  (Q1, [answer by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/629#issuecomment-8219162453)).
  The rule for #226 is replaced: at that time, a draft had no complete run for every
  commit in practice. Today it has, and the merge queue tests each change again with
  the newest `main`. The second run costs about 40 minutes of the shared runners.
  Every guide that says CI starts on *ready* is corrected.
- Q: Which requirement does this repair cite, now that it rewrites the chapter of
  `docs/testing.md` cited so far? → A: FR-013 of
  [`specs/222-faster-mermaid-validation`](../222-faster-mermaid-validation/spec.md),
  which keeps Windows as a separate check, nightly and on demand. What is built
  doesn't change (agent decision Q4).

## User Scenarios & Testing

### User Story 1 - A Windows result every morning (Priority: P1)

As the maintainer, who works on Windows, I want the nightly check to finish, so
that a red result means a fault and not a lack of time.

**Independent Test**: Start the check by hand on the branch and read its result
and duration.

**Acceptance Scenarios**:

1. **Given** no fault, **When** the check runs, **Then** it does the preparation,
   the checks and the console tests without a browser, and is green within its limit.
2. **Given** one of these parts fails, **When** the check runs, **Then** it is red.
3. **Given** the check is red or cancelled, **When** a pull request is checked or
   merged, **Then** the result there doesn't change.
4. **Given** a step that the Windows check shares with the Ubuntu checks changes in
   only one of the two, **When** the repository's tests run, **Then** they fail.

### User Story 2 - Instructions that lead somewhere (Priority: P2)

As a maintainer, I want the guide to say what the nightly check covers and what to
do with a failure, so that nobody reports to a closed issue.

**Independent Test**: Read the guide and follow its links.

**Acceptance Scenarios**:

1. **Given** a red nightly check, **When** a maintainer follows the guide, **Then**
   it asks for a new issue only after somebody has looked at the failure.
2. **Given** the shorter check, **When** a contributor reads any guide that
   mentions it, **Then** the guide names the parts that no longer run on Windows.

### User Story 3 - No repeated CI (Priority: P3)

As a maintainer, I want CI not to start again when I only mark a pull request
ready, so that runners aren't used twice for the same commit.

**Independent Test**: Mark a draft ready whose commit is already tested.

**Acceptance Scenarios**:

1. **Given** a draft whose commit passed CI, **When** it is marked ready, **Then**
   no new CI run starts and the required checks stay green.
2. **Given** a pull request that is opened, reopened or gets a commit, also a
   draft, **When** that happens, **Then** the complete CI starts as before.

### Edge Cases

- A pull request is marked ready while its CI still runs: that run goes on.
- The base branch moved after the last run: the merge queue tests the combination.
- The checks and reviews that must react to *ready* keep doing so: `SDD gates` and
  the spec-conformance review.

## Requirements

### Functional Requirements

- **FR-001**: The nightly Windows check MUST run exactly the preparation, the
  checks and the console tests without a browser, plus the setup they need.
- **FR-002**: It MUST NOT run the runtime tests, the browser tests, the rendering of
  the documentation, the audit of packages or the test of the failure handling.
  They stay required on Ubuntu.
- **FR-003**: It MUST keep its schedule, its start by hand, its name and its
  independence from the required checks.
- **FR-004**: A test in the repository MUST fail if a step of the Windows check
  differs from the matching step of the Ubuntu checks, or if one of the three
  parts is missing.
- **FR-005**: The guides MUST say what the check covers and that Windows evidence no
  longer exists for the other parts. They MUST ask for a new issue only when
  somebody has looked at a failure, and MUST NOT point to issue #232 for that.
- **FR-006**: Marking a pull request ready MUST NOT start the complete CI again.
  This replaces FR-010 and the ready part of FR-009 in
  [`specs/226-ci-delivery-latency`](../226-ci-delivery-latency/spec.md): a pull
  request that becomes ready neither starts a run nor cancels one that still runs.
  The files of spec 226 stay as they are.
- **FR-007**: No other event that starts CI and no required check may change.
- **FR-008**: No guide may say that CI starts when a pull request is marked ready.
  Each guide that says so MUST be corrected.

## Success Criteria

- **SC-001**: One run started by hand on the final change is green.
- **SC-002**: That run ends at least 10 minutes before its limit.
- **SC-003**: After a pull request is marked ready, there are no additional runs of
  CI for its commit.
- **SC-004**: No guide points to a closed issue for reporting a Windows failure, and
  none says that CI starts on *ready*.

## Assumptions

- **The 55-minute limit stays.** The time without a browser isn't measured yet. If
  the run started by hand shows a lot of room, the limit can be lowered later.
- **A person starts that run**, because the agent can't start workflows.
- **A real fault that this run finds** gets its own issue. This one stays open until a
  run is green.
- **The failure of 30 December is in the runtime tests**, in the recording of a write
  under way. After this change such a failure is no longer seen on Windows. The
  issue decided to leave these tests out.
- **The offline comparison of test times** from
  [`specs/269-browser-test-profiling`](../269-browser-test-profiling/spec.md) needs a
  complete Windows run, which the nightly check no longer supplies. The tool
  stays unchanged, and the guide says so. Nothing records such times today.
- **No job waits for *ready*.** No job in CI depends on whether a pull request is a
  draft, and a test in the repository forbids such a condition.

Visual decision: nothing visual is added; only text in existing guides changes
Diagram decision: not required
