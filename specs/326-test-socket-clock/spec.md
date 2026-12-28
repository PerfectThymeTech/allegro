# Feature Specification: A small clock correction doesn't end a test session

**Issue**: [#326](https://github.com/PerfectThymeTech/allegro/issues/326)

**Observed behavior**: A tester gets a valid ticket, and a few milliseconds
later the test session's connection is refused. The test output shows only that
the connection closed, not why.

**Expected behavior**: The connection opens after a valid ticket. If it is
refused, the test output names the close code and reason.

**Cause**: Plausible, but not proven for the CI failure, whose log has no clock
data. A throwaway test on the current code showed that a small backward
correction of the system clock causes the same failure:

| Clock that steps back | When | Smallest step that failed in the probe | Result |
| --- | --- | --- | --- |
| Management application | Between ticket and connection | 500 ms (1 ms passed, because more time than that had gone by) | Refused before opening, as in CI: 1008 `test_permission_denied` |
| Management application | During the test session | 1 ms | Session ends: 1008 `test_unavailable` |
| Conversation runtime | Between ticket and connection | 20 ms (1 ms passed) | Session fails: `upstream_unavailable` |
| Conversation runtime | During the test session | 20 ms (1 ms passed) | Session ends: 1008 `unauthorized` |

The probe tried 1, 500 and 1500 ms on the management application, and 1, 20, 500
and 1500 ms on the runtime. The allowed clock skew was one second.

```sdd-scope
{
  "repair": true,
  "expected": "A valid ticket opens its test session although the system clock steps back slightly, and a refused connection shows its close code and reason in the test output.",
  "source": {
    "kind": "contract",
    "revision": "1c8f62e6cb38883c5bca554073e5ebef839e538c",
    "reference": "specs/002-multimodal-agent-management/contracts/conversation.md#L50-L54",
    "authority": "Merged conversation contract of feature 002. It requires a finite reviewed skew bound, but also says to reject backward time, which conflicts with the fix suggested in issue 326. Feature 002 predates the gate ledger, so its approval is not recorded."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers would keep sessions that are refused or ended today."},
    "intentChanged": {"value": "unknown", "fact": "The contract of feature 002 says to reject backward time; clarify question Q1 asks whether small steps may be tolerated."},
    "interaction": {"value": "no", "fact": "No page, text or control changes."},
    "interface": {"value": "no", "fact": "Messages, fields, close codes, close reasons and settings stay as documented."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and single use of tickets stay as they are."},
    "security": {"value": "unknown", "fact": "A clock check that guards ticket and admission time limits would become more tolerant; clarify question Q1 decides whether and where."},
    "privacy": {"value": "no", "fact": "No caller or tester content is newly kept, sent or logged."},
    "breaking": {"value": "no", "fact": "Clients see the same messages; only sessions refused or ended today would go on."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-test-session-socket-issue`

**Created**: 2026-12-28

**Status**: Draft

**Input**: "[Bug]: Test session socket is sometimes refused right after its
ticket was issued"

**Restores**: `FR-016` of the
[management spec](../002-multimodal-agent-management/spec.md): authorized
managers can start and stop browser tests of published configuration.

## User Scenarios & Testing

### User Story 1 - Keep the test session after a small clock correction (Priority: P1)

As a tester, I want my test session to open and go on when a server corrects its
clock slightly, so that I don't have to start again.

**Why this priority**: It removes the likely cause of the refusal.

**Independent Test**: Step the system clock back at each point of the journey
and check whether the session opens, answers and ends normally.

**Acceptance scenarios**:

| # | Given | When | Then |
| --- | --- | --- | --- |
| 1 | A valid ticket | The system clock steps back within the allowed skew before the connection | The session opens |
| 2 | An open test session | The system clock steps back within the allowed skew | The session goes on, and the tester gets a reply |
| 3 | A valid ticket or an open session | The system clock steps back by more than the allowed skew | It is refused or ended, as today |
| 4 | A valid ticket or an open session | The clock that measures elapsed time goes back at all | It is refused or ended, as today |

### User Story 2 - See why a connection was refused (Priority: P2)

As a developer, I want a failed end-to-end test to say why the connection was
refused, so that I don't have to guess.

**Why this priority**: The cause in CI isn't proven. The next failure must
explain itself if it is something else.

**Independent Test**: Make the application refuse the connection and read the
test output.

**Acceptance scenarios**:

1. **Given** a refused connection, **When** the end-to-end test fails, **Then**
   its output names the close code and the close reason.

### Edge Cases

- **The allowed skew is zero**: every backward step is refused, as today.
- **The clock steps back while a ticket is being issued**: the ticket is still
  valid and doesn't appear to be issued before its request began.
- **The clock steps back near a time limit**: no time limit gets longer than
  the one that was signed or configured.

## Requirements

### Functional Requirements

- **FR-001**: A backward step of the system clock within the allowed skew MUST
  NOT refuse or end a test session. *Q1 decides whether this applies, and to
  which checks.*
- **FR-002**: A backward step larger than the allowed skew MUST be refused, and
  so MUST any backward step of the clock that measures elapsed time.
- **FR-003**: Tolerating a step MUST NOT extend the validity of a ticket, the
  ten-second admission limit or any other time limit beyond its signed or
  configured value.
- **FR-004**: When the connection is refused in an end-to-end test, the test
  output MUST name the close code and reason.
- **FR-005**: What the browser receives for a refusal MUST stay as it is. *Q2
  asks whether the server also records that the clock was the cause.*

## Success Criteria

### Measurable Outcomes

- **SC-001**: Tests for scenarios 1 and 2 fail before the correction and pass
  with it. Tests for scenarios 3 and 4 pass before and after.
- **SC-002**: A refused connection in the end-to-end test shows its close code
  and reason without a rerun or a debugger.
- **SC-003**: All existing tests pass. An assertion changes only if it demands
  refusal of a small backward step.

## Assumptions

- The allowed skew stays between zero and one second, and its configured values
  don't change.
- Recovery after a step larger than the allowed skew stays as it is.
- The files of feature 002 aren't edited. If Q1 allows small steps, this spec
  records the new rule and the maintained documentation explains it.
