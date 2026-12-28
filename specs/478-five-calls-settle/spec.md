# Feature Specification: Five calls can store their changes at the same moment

**Issue**: [#478](https://github.com/PerfectThymeTech/allegro/issues/478)

**Observed behavior**: All calls share one record. When five calls change it in
step, one of them can lose every try and give up. Its slot then stays taken
until a time limit has passed.

**Expected behavior**: At the declared limit of five calls, each call can store
its change, also when all five do so at the same moment.

```sdd-scope
{
  "repair": true,
  "expected": "With five calls at a time, each call can store its change to the shared record also when all five write at the same moment, so no slot stays taken because of the other calls.",
  "source": {
    "kind": "spec",
    "revision": "caa417712c89b49182772fdeed6b3a5bda382da3",
    "reference": "specs/008-allegro-platform-hardening/spec.md#FR-015",
    "authority": "Merged spec of feature 008: a test slot is released within 30 seconds after a failure of any kind. FR-018 sets the limit of five slots. The feature predates the gate ledger."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only how often a call tries again to store its change differs, inside the conversation service."},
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
at the limit of five slots in its FR-018.

## User Scenarios & Testing

### User Story 1 - No call loses its change to the others (Priority: P1)

As a manager, I want my slot to be free after my call, no matter what the other
four calls do at that moment.

**Independent Test**: Let five calls change the shared record in step, so that
only one of them succeeds per round.

**Acceptance Scenarios**:

1. **Given** five calls with a finished model request, **When** all of them
   settle it in step, **Then** all five settlements are stored.
2. **Given** a call that can't store its change before its time limit,
   **When** the limit passes, **Then** it ends as before.

### Edge Cases

- Five calls that end in step each need two changes to free their slot. Whether
  this case belongs to the repair is open (Q2).

## Requirements

### Functional Requirements

- **FR-001**: With five calls at a time, each call MUST be able to store its
  change, also when all five write in step.
- **FR-002**: The existing time limit of each operation MUST stay the limit in time.
- **FR-003**: There MUST be no waiting between tries and no new setting.

## Success Criteria

### Measurable Outcomes

- **SC-001**: One test with five writers in step fails without the correction
  and passes with it.

## Assumptions

- The correction replaces the limit of four tries that features 002 and 008
  describe. Their documents stay as they are. The existing test of that limit
  changes with the correction.
- The failed merge queue run named in the issue wasn't caused by this limit.
  This correction isn't expected to stop that test from failing. Where the test
  is handled is open (Q1).
