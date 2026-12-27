# Feature Specification: The Overview refreshes on time while the page keeps rendering

**Issue**: [#458](https://github.com/PerfectThymeTech/allegro/issues/458)

**Observed behavior**: While **Live now** is on the Overview, the other cards
load once and never refresh. Two browser tests of the Overview therefore fail
from time to time.

**Expected behavior**: While the page is open and visible, the cards refresh
every 60 seconds, however often the page renders in between.

**Cause**: The timer behind the refresh starts again with every render, and
**Live now** renders the page about every 5 seconds. So the 60 seconds never end.

```sdd-scope
{
  "repair": true,
  "expected": "A repeating check of an open, visible page runs on time and with the latest state of the page, however often the page renders in between.",
  "source": {
    "kind": "spec",
    "revision": "commit:fee27dbf5b42c9d60de50268a6da75aea081822d",
    "reference": "specs/148-overview-kpis/spec.md#FR-009",
    "authority": "Approved and merged spec of issue 148: while the page is open and visible, the cards refresh every 60 seconds."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the timer inside the management app changes; it keeps running while the page renders."},
    "intentChanged": {"value": "no", "fact": "Specs 148 and 173 already require the refresh every 60 seconds."},
    "interaction": {"value": "no", "fact": "Controls, texts, layout, focus and announcements stay the same; the refresh that was missing happens as approved."},
    "interface": {"value": "no", "fact": "No API, event or contract changes; the checks send the requests they were always meant to send."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "No trust boundary or validation changes."},
    "privacy": {"value": "no", "fact": "No new data reaches the browser or a log."},
    "breaking": {"value": "no", "fact": "Intervals and the behavior on a hidden page stay as they are."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/test-browser-stop-losing-refresh-overview` | **Created**: 2026-12-27 | **Status**: Draft

**Input**: "[Bug]: Two Overview browser tests sometimes miss a refresh", and the
[decision on the diagnosis](https://github.com/PerfectThymeTech/allegro/pull/459#issuecomment-8126702982)

**Restores**: FR-009 of [`specs/148-overview-kpis`](../148-overview-kpis/spec.md)
and FR-009 of [`specs/173-overview-release-attention`](../173-overview-release-attention/spec.md).

## User Scenarios & Testing

### User Story 1 - The cards stay current (Priority: P1)

As an editor who keeps the Overview open, I want its cards to stay current.

**Independent Test**: Render a page several times before a repeating check is
due, and see whether the check still runs.

**Acceptance Scenarios**:

1. **Given** a check every 60 seconds, **When** the page renders three times
   within the first 60 seconds, **Then** the check runs after 60 seconds, not later.
2. **Given** the same page, **When** the check runs, **Then** it uses the state
   of the last render, not of the first.

## Requirements

### Functional Requirements

- **FR-001**: While a page is open and visible, its repeating checks MUST run at
  their interval, however often the page renders in between.
- **FR-002**: Each check MUST use the latest state of the page.
- **FR-003**: Intervals, the start and stop of a check, and the behavior on a
  hidden page MUST stay as they are.

## Success Criteria

### Measurable Outcomes

- **SC-001**: One test for both scenarios fails without the correction and passes with it.
- **SC-002**: Each of the two unstable tests, unchanged, runs 20 times under the CPU
  load that made it fail, and no run fails because the page lost a refresh.

## Assumptions

- Other pages share the timer. Their checks now also run on time, as they were
  always meant to.
- Out of scope: longer waits or repeats in the two unstable tests.
