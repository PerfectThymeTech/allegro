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
| Management application | Between ticket and connection | 20 ms | Refused before opening, as in CI: 1008 `test_permission_denied` |
| Management application | During the test session | 1 ms | Session ends: 1008 `test_unavailable` |
| Conversation runtime | Between ticket and connection | 20 ms | Session fails: `upstream_unavailable` |
| Conversation runtime | During the test session | 20 ms | Session ends: 1008 `unauthorized` |

The probe tried 1, 20, 500, 900 and 1500 ms. Where 1 ms passed, more time than
that had gone by since the previous reading. The allowed clock skew was one
second.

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
    "intentChanged": {"value": "yes", "fact": "Q1 answered A: a backward step of at most the allowed skew is tolerated. The contract of feature 002 said to reject backward time."},
    "interaction": {"value": "no", "fact": "No page, text or control changes."},
    "interface": {"value": "no", "fact": "Messages, fields, close codes, close reasons and settings stay as documented."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and single use of tickets stay as they are."},
    "security": {"value": "yes", "fact": "Q1 answered A: the clock checks that guard ticket and admission time limits accept a small backward step. No limit gets longer."},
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

## Clarifications

### Session 2026-12-28

- Q1: May a small backward step of the system clock be tolerated, and in which
  checks? → A: yes, a step of at most the allowed skew (one second at most), in
  all four checks: the ticket and connection check, the management application's
  link to the runtime, and the runtime's admission and permit checks. A larger
  step, or any step back of the clock that measures elapsed time, stays refused.
  No limit gets longer than its signed or configured value. Each application has
  one shared rule instead of a copy in every check.
  ([answer](https://github.com/PerfectThymeTech/allegro/pull/495#issuecomment-8156699438);
  covers FR-001 to FR-003)
- Q2: Should the server log say when the clock was the cause? → A: yes, one log
  entry with a fixed code and without content.
  ([same answer](https://github.com/PerfectThymeTech/allegro/pull/495#issuecomment-8156699438);
  covers FR-004 and FR-005)
- Q3: Where does the shared rule apply? → Once per application, where it reads the
  clock. Its other time limits, for example for replies and cleanup, then see the
  same time as the four checks. (agent decision Q3)
- Q4: What about a fifth clock comparison, found while testing the design? The
  runtime fails a session when the ticket's admission deadline is more than ten
  seconds after its own clock, so a step of 20 ms on the runtime still failed.
  → The runtime uses the earlier of the two times. That can only shorten the
  limit. (agent decision Q4)
- Q5: When is the log entry written? → Once for each refused clock step, not once
  for each refusal, because cleanup would otherwise repeat it. (agent decision Q5)
- Q6: What if several small steps follow each other? → If they add up to more than
  the allowed skew before the clock has caught up, they count as one larger step.
  (agent decision Q6)
- Q7: What if separate small steps each caught up, but one check didn't read the
  clock in between? → That check compares both clocks since its own last reading,
  as today, and refuses if they drifted apart by more than the allowed skew.
  (agent decision Q7)

## User Scenarios & Testing

### User Story 1 - Keep the test session after a small clock correction (Priority: P1)

As a tester, I want my test session to open and go on when a server corrects its
clock slightly, so that I don't have to start again.

**Why this priority**: It removes the likely cause of the refusal.

**Independent Test**: Step the system clock back at each point of the journey
and check whether the session opens, answers and ends normally.

Acceptance scenarios: the four rows below, and one more for User Story 2.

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

**Scenario**:

1. **Given** a refused connection, **When** the end-to-end test fails, **Then**
   its output names the close code and the close reason.

### Edge Cases

- **The allowed skew is zero**: every backward step is refused, as today.
- **The clock steps back while a ticket is being issued**: the ticket is still
  valid and doesn't appear to be issued before its request began.
- **Several small steps in a row**: if they add up to more than the allowed skew
  before the clock has caught up, they count as one larger step. Steps that add
  up to more than the allowed skew between two readings of the same check are
  still refused by that check, as today, without the log entry of FR-005.
- **The clock steps back near a time limit**: no time limit gets longer than
  the one that was signed or configured.

## Requirements

### Functional Requirements

- **FR-001**: A backward step of the system clock within the allowed skew MUST
  NOT refuse or end a test session. This applies to the ticket and connection
  check, the management application's link to the runtime, and the runtime's
  admission and permit checks. The runtime MUST also accept a ticket whose
  admission deadline is up to the allowed skew later than ten seconds after its
  own clock, and then use the earlier time.
- **FR-002**: A backward step larger than the allowed skew MUST be refused, and
  so MUST any backward step of the clock that measures elapsed time.
- **FR-003**: Tolerating a step MUST NOT extend the validity of a ticket, the
  ten-second admission limit or any other time limit beyond its signed or
  configured value.
- **FR-004**: When the connection is refused in an end-to-end test, the test
  output MUST name the close code and reason.
- **FR-005**: What the browser receives for a refusal MUST stay as it is. The
  server MUST write one log entry with a fixed code, and without content, for
  each clock step that it refuses.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Tests for scenarios 1 and 2 fail before the correction and pass
  with it. Tests for scenarios 3 and 4 pass before and after.
- **SC-002**: A refused connection in the end-to-end test shows its close code
  and reason without a rerun or a debugger.
- **SC-003**: All existing tests pass. An assertion changes only if it demands
  refusal of a small backward step.
- **SC-004**: A refused clock step leaves exactly one log entry with its fixed
  code, and a tolerated one leaves none.

## Assumptions

- The allowed skew stays between zero and one second, and its configured values
  don't change.
- Recovery after a step larger than the allowed skew stays as it is: the
  application refuses test sessions until it restarts.
- The files of feature 002 aren't edited. For small steps, this spec replaces
  "Reject untrusted clocks, excessive skew or backward time" in its conversation
  contract, and the maintained documentation explains the new rule.
