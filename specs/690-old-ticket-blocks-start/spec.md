# Feature Specification: An old ticket never blocks the next start of a test

**Issue**: [#690](https://github.com/PerfectThymeTech/allegro/issues/690)

**Observed behavior**: Someone starts a test in Test Lab and breaks the start off, for
example by reloading the page. If the next start comes about nine seconds later, it can
fail with "Unavailable", or with "The replay didn't start. Unavailable" for a comparison.
A moment later, it works again.

**Expected behavior**: The next start works, no matter how old the unused ticket of the
earlier start is.

**Cause**: Each start gets a ticket that is valid for ten seconds. A start that was broken
off leaves its ticket unused. When a connection opens, the time for signing in is taken
from the unused ticket with the **least** time left, also if the connection belongs to
another ticket. If that old ticket has no time left after the one second that is taken off
for differences between clocks, the connection is refused before it can sign in.

**Effect**: People see an error for a start that was fine. In our own browser tests, one
test failed in about a third of the runs and threw pull requests out of the merge queue
([#686](https://github.com/PerfectThymeTech/allegro/issues/686)).

```sdd-scope
{
  "repair": true,
  "expected": "An old, unused ticket never shortens the time of another start and never refuses it. Signing in still takes at most three seconds, and each ticket still works once, only for its own user, session and request, and never after its own time is over.",
  "source": {
    "kind": "contract",
    "revision": "commit:66caffc04bce40d15a38a5b0bafd120083a17349",
    "reference": "specs/002-multimodal-agent-management/contracts/conversation.md#one-end-to-end-admission-deadline",
    "authority": "The implemented contract of feature 002 gives each start its own ten seconds and limits the first message to three seconds or the time that this start has left. Issue 690 states that another ticket must not count."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the time limit that management calculates when a connection opens changes."},
    "intentChanged": {"value": "no", "fact": "The contract of feature 002 already gives each start its own time."},
    "interaction": {"value": "no", "fact": "No page, text or control changes. An error that was wrong no longer appears."},
    "interface": {"value": "no", "fact": "Addresses, messages, close codes and reasons stay the same."},
    "data": {"value": "no", "fact": "Tickets are kept in memory as before. No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and the binding of a ticket to its user, session and request are untouched."},
    "security": {"value": "no", "fact": "The ticket that is used is still checked against its own time after signing in, it still works once, and signing in still takes at most three seconds."},
    "privacy": {"value": "no", "fact": "No content is read, logged or stored in addition."},
    "breaking": {"value": "no", "fact": "Every start that works today still works."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-next-start-failure` | **Created**: 2027-01-01 | **Status**: Draft

**Input**: "A start that was broken off can make the next one fail with 'Unavailable'"

**Restores**: [One End-to-End Admission Deadline](../002-multimodal-agent-management/contracts/conversation.md#one-end-to-end-admission-deadline)
in the contract of feature 002.

## User Scenarios & Testing

### User Story 1 - The next start works (Priority: P1)

As a person who tests an agent, I want to start again right after I broke a start off, so
that I don't see an error that has nothing to do with my new start.

**Why this priority**: It is the whole repair.

**Independent Test**: Leave one ticket unused, start again when it is about nine seconds
old, and sign in.

**Acceptance Scenarios**:

1. **Given** an unused ticket that is 8.9, 9.0, 9.5 or 9.99 seconds old, **When** a second
   start of the same person connects and signs in with its own ticket, **Then** it works.
2. **Given** an old ticket whose time is over and a fresh one, **When** a connection signs
   in with the old ticket, **Then** it is refused, and the fresh ticket still works.
3. **Given** only tickets whose time is over, **When** a connection opens, **Then** it is
   refused before it can sign in, as today.
4. **Given** several unused tickets with time left, **When** a connection opens, **Then**
   it has the longest of these times for signing in, but at most three seconds.

### Edge Cases

- A connection uses a ticket that runs out while it signs in, and a fresher ticket exists:
  the ticket is refused, because its own time counts.
- The only ticket is nearly over: the connection still has only the time that is left.

## Requirements

### Functional Requirements

- **FR-001**: An unused ticket MUST NOT shorten the time of another start or refuse it.
- **FR-002**: The time for signing in MUST be the longest time that any unused ticket of
  this person and session has left, and at most three seconds. Tickets whose time is over
  don't count. If none is left, the connection MUST be refused as today.
- **FR-003**: A ticket MUST still work only once, only for its own user, session and
  request, and never after its own time is over, also if a fresher ticket exists.

## Success Criteria

### Measurable Outcomes

- **SC-001**: The automated test of scenario 1 works at all four ages. At each of them it
  fails before the change.
- **SC-002**: Automated tests cover scenarios 2 to 4, and the existing tests of tickets
  and connections pass unchanged.

## Assumptions

- A ticket's time is over one second before its ten seconds end, as `int` is set today.
  This second for differences between clocks stays.

## Out of scope

- The runtime, new settings and other limits.
- Taking a ticket back when a start is broken off.
- The browser test of #686 itself.
