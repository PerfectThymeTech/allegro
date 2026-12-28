# Feature Specification: Five calls can store their changes at the same moment

**Issue**: [#478](https://github.com/PerfectThymeTech/allegro/issues/478)

**Observed behavior**: All calls share one record. When five calls change it in
step, one of them can lose every try and give up. Its slot then stays taken
until a time limit has passed.

**Expected behavior**: At the declared limit of five calls, each call can store
its change, also when all five do so at the same moment.

**Cause of the failed run**: The issue suspected this limit behind a failed load
test in the merge queue. The reproduction showed something else. The calls of
that test can't conflict with each other. The test releases five model answers
and ends the calls after a fixed 0.2 seconds. If the fifth request is settled
later than that, its call truthfully reports an open cleanup. Why it was late in
that run isn't proven.

```sdd-scope
{
  "repair": true,
  "expected": "With five calls at a time, each call can store its change to the shared record also when all five write at the same moment, so no slot stays taken because of the other calls. The load test that failed in the merge queue waits until all five requests are settled.",
  "source": {
    "kind": "contract",
    "revision": "caa417712c89b49182772fdeed6b3a5bda382da3",
    "reference": "specs/008-allegro-platform-hardening/contracts/test-authority.md#guarantees",
    "authority": "Merged contract of feature 008. G1: a slot is released within 30 seconds after a failure of any kind (FR-015). G4: at most five slots (FR-018). The feature predates the gate ledger, so its spec has no recorded approval to cite."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only how often a call tries again to store its change differs, inside the conversation service, and how one test waits."},
    "intentChanged": {"value": "no", "fact": "Feature 008 already requires slots to be released after any failure, at up to five calls."},
    "interaction": {"value": "no", "fact": "No control, text or spoken line changes."},
    "interface": {"value": "no", "fact": "No API, event or setting changes."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "Every try still checks ownership and the newest version of the record."},
    "privacy": {"value": "no", "fact": "No new data is stored or logged."},
    "breaking": {"value": "no", "fact": "A change that succeeds today succeeds in the same way."},
    "destructive": {"value": "no", "fact": "Nothing is deleted that isn't deleted today."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-fifth-call-slot-issue` | **Created**: 2026-12-28 | **Status**: Draft

**Input**: "[Bug]: The fifth of five calls can keep its slot when all of them settle at the same moment"

**Restores**: FR-015 of [`specs/008-allegro-platform-hardening`](../008-allegro-platform-hardening/spec.md),
at the limit of five slots in its FR-018. Its
[contract](../008-allegro-platform-hardening/contracts/test-authority.md#guarantees)
states both as guarantees G1 and G4.

## User Scenarios & Testing

### User Story 1 - No call loses its change to the others (Priority: P1)

As a manager, I want my slot to be free after my call, no matter what the other
four calls do at that moment.

**Independent Test**: Let five calls change the shared record in step, so that
only one of them succeeds per round.

**Acceptance Scenarios**:

1. **Given** five calls with a finished model request, **When** all of them
   settle it in step, **Then** all five settlements are stored.
2. **Given** five calls that have ended, **When** all of them free their slot in
   step, **Then** all five slots are free.
3. **Given** a call that can't store its change before its time limit,
   **When** the limit passes, **Then** it ends as before.

### User Story 2 - The load test fails only for a real fault (Priority: P2)

As a maintainer, I want the load test of five greetings to pass on a busy
machine, so that it doesn't block a pull request that has nothing to do with it.

**Independent Test**: Let the five model requests take longer than 0.2 seconds
to finish after they are released.

**Acceptance Scenarios**:

1. **Given** five requests that finish late, **When** the test ends the calls,
   **Then** it has waited for all five and passes.
2. **Given** a request that is never settled, **When** the test waits for it,
   **Then** the test fails.

### Edge Cases

- A call that frees its slot changes the record twice. The other four calls can
  win up to eight times before it does.
- A call that keeps losing for another reason still gives up, after ten tries or
  at its time limit, whichever comes first.

## Clarifications

### Session 2026-12-28

Decided in a
[comment on pull request #479](https://github.com/PerfectThymeTech/allegro/pull/479#issuecomment-8144975670)
that answers `P478C1`. Copilot decided both points under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
of @marvinbuss and posted them from his account. They aren't personal decisions
of his.

- Q1: Should the failed load test be handled in its own issue? → No, it is
  corrected here (option B). It waits until all five requests are settled, not
  for a fixed time, and still fails if one never is. Any other test in the same
  file that waits for a fixed time before it ends calls is corrected the same way.
- Q2: Should the number of tries be 10 instead of 8? → Yes, 10 (option A), the
  same everywhere, with the reason next to the number. The existing test that
  expects exactly four tries is adapted.

## Requirements

### Functional Requirements

- **FR-001**: With five calls at a time, each call MUST be able to store its
  change, also when all five write in step. A call MUST try up to ten times,
  for every kind of change.
- **FR-002**: The existing time limit of each operation MUST stay the limit in time.
- **FR-003**: There MUST be no waiting between tries and no new setting.
- **FR-004**: The load test MUST wait until all five requests are settled before
  it ends the calls, and MUST fail if one never is.

## Success Criteria

### Measurable Outcomes

- **SC-001**: One test with five writers in step fails without the correction
  and passes with it. It covers settling a request and freeing a slot.
- **SC-002**: The load test passes when the five requests finish 0.3 seconds
  after their release. Before the correction it fails then with the result of
  the merge queue.

## Assumptions

- The correction replaces the limit of four tries that features 002 and 008
  describe. Their documents stay as they are. The existing test of that limit
  changes with the correction.
- The load test of the five greetings is the only one in its file that waits for
  a fixed time before it ends calls.
