# Feature Specification: An expired voice session always says that it expired

**Issue**: [#666](https://github.com/PerfectThymeTech/allegro/issues/666)

**Restores**: the reason `session_expired` in the error rules of
[contract 003](../003-codebase-simplification/contracts/conversation-endpoints.md), published in
[the conversation endpoints](../../docs/conversation-endpoints.md) with the close code 4401

**Observed behavior**: When a voice session expires, the client sometimes gets 4403
`session_terminal` or 4502 `model_unavailable` instead of 4401 `session_expired`. It depends on
which part of the runtime notices the expiry first.

**Expected behavior**: A voice session that ended because it expired always closes with 4401
`session_expired`, whichever part notices it first.

```sdd-scope
{
  "repair": true,
  "expected": "A voice session that ended because it expired always closes with 4401 and the reason session_expired, whichever part of the runtime notices the expiry first.",
  "source": {
    "kind": "contract",
    "revision": "ac702e2ec5fc270b7932e7cb0eb235ec1a723675",
    "reference": "specs/003-codebase-simplification/contracts/conversation-endpoints.md#L23",
    "authority": "Merged endpoint contract of feature 003: every error carries a fixed reason, and session_expired is one of those under unauthorized. Feature 003 predates the gate ledger, so its approval is not recorded."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Clients get another of the documented close codes when a session expires in the affected order."},
    "intentChanged": {"value": "no", "fact": "The contract and issue 666 already want session_expired for an expired session."},
    "interaction": {"value": "no", "fact": "The Test page already has its message for an expired test; no control or text changes."},
    "interface": {"value": "no", "fact": "No code, reason or message is added or removed; only the choice between documented ones is corrected."},
    "data": {"value": "no", "fact": "No stored data changes its form."},
    "access": {"value": "no", "fact": "No permission or role changes."},
    "security": {"value": "no", "fact": "An expired session is still refused at the same moment; only the reported reason changes."},
    "privacy": {"value": "no", "fact": "The reason is a fixed word without personal data."},
    "breaking": {"value": "no", "fact": "Clients already handle 4401 session_expired, the usual result today."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores today's behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-expired-voice-sessions-test`
**Created**: 2026-12-31
**Status**: Draft
**Input**: "A test of expired voice sessions fails at random (4403 instead of 4401)"
Acceptance scenarios: the voice relay notices the expiry first, another part notices it first, a ping after the expiry, and a session that ended for another reason

## Clarifications

### Session 2026-12-31

- Q: Does the caller voice of the evaluation get the same correction as the Test page? → A: Yes,
  both endpoints are corrected, each with its own test. (Q1, FR-001,
  [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/667#issuecomment-8243939668))
- Q: Which reason does the client get if another failure ends the session, and it also expires
  before it is closed? → A: The first cause: a lost authority stays 4403, a failed voice model
  stays 4502. (Q2, FR-003,
  [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/667#issuecomment-8243939668))

The same comment limits the change: "keep the first reason where it is noticed, and use it when
the connection is closed. No new state and no new setting."

## What was observed

Two background tasks can win and lose the reason. Each was forced to notice the expiry first, on
a copy of the runtime.

| Who notices first | Test page | Caller voice of the evaluation |
| --- | --- | --- |
| The **voice relay**, which exchanges sound and events with the voice model (GPT-Live) | 4403 or 4502 | 4502, sometimes 4500 `internal_error` |
| The **work on a caller's request**, which runs the agents | 4502 | Has no such task |

- **The voice relay** treats the expiry like a failed voice model and marks the session as ended.
  If another part checks next, it finds an ended session (4403). If the relay finishes first, the
  client gets 4502. On the Test page with a `ping`, 11 of 12 forced runs reached the end of the
  session: 7 closed with 4403, 4 with 4502 and none with 4401. The twelfth sent its `ping` before
  the expiry.
- **The work on a request** ends the session itself and doesn't pass the reason on. This was
  forced at each of the three moments at which a simple request checks the session. An expiry
  during an agent's call to a customer system gets lost in the same task.

Without a forced order, 150 of 150 runs on a busy machine passed, so repeating the test alone
doesn't prove a fix. The
[failed run](https://github.com/PerfectThymeTech/allegro/actions/runs/52892886595) fits the
relay, because its test has no request, but its log doesn't name the task. The issue doesn't
mention 4502, 4500, the work on a request or the caller voice.

## User Scenarios & Testing

### User Story 1 - The right reason for an expired session (Priority: P1)

As a tester, I want an expired voice test to say that it expired, so that I start a new one
instead of looking for a missing permission or a broken voice model.

**Independent Test**: Let a session expire, force each part to notice it first, and compare the
close code and the reason.

**Acceptance Scenarios**:

1. **Given** an open voice session, **When** it expires and the voice relay notices it first,
   **Then** it closes with 4401 `session_expired`.
2. **Given** an open voice session with a request in progress, **When** it expires and the work
   on the request notices it first, **Then** it closes with 4401 `session_expired`.
3. **Given** an open call of the evaluation's caller voice, **When** its session expires and the
   voice relay notices it first, **Then** it closes with 4401 `session_expired`.
4. **Given** an expired voice session, **When** the client sends a `ping`, **Then** it gets no
   `pong`, and the session closes with 4401 `session_expired`.

### User Story 2 - Other endings keep their reason (Priority: P1)

As an operator, I want a session that ended for another reason to keep that reason, so that a
real failure isn't hidden behind an expiry.

**Independent Test**: End sessions that haven't expired through a lost authority and a failed
voice model, and compare the results with today's.

**Acceptance Scenarios**:

1. **Given** a session that hasn't expired, **When** it loses its authority, **Then** it closes
   with 4403 `session_terminal`, as today.
2. **Given** a session that hasn't expired, **When** the voice model fails, **Then** it closes
   with 4502 `model_unavailable`, as today.
3. **Given** a session that ended for one of these reasons, **When** its time also runs out before
   the connection is closed, **Then** it keeps the first reason.

### User Story 3 - A reliable test (Priority: P2)

As a maintainer, I want the test of expired sessions to give the same result every time, so that
it doesn't throw a pull request out of the merge queue.

**Independent Test**: Run the test 50 times in a row on a busy machine.

**Acceptance Scenarios**:

1. **Given** a busy machine, **When** the test runs 50 times in a row, **Then** it passes each time.

### Edge Cases

- Another failure ends the session and it expires before it is closed: the first cause wins.
- The time of a call of the caller voice is used up: unchanged, it ends with `time_limit`.
- A conversation in text mode expires: unchanged, this feature covers voice sessions only.
- The service ends a call with a goodbye at the idle or time limit: unchanged.

## Requirements

### Functional Requirements

- **FR-001**: A voice session that ended because it expired MUST close with 4401 and the reason
  `session_expired`, whichever part of the runtime notices the expiry first. This applies to the
  Test page and to the caller voice of the evaluation.
- **FR-002**: A `ping` MUST NOT keep an expired session alive or get a `pong`.
- **FR-003**: A session that ended for another reason before it expired MUST keep today's close
  code and reason, also if it expires before the connection is closed.
- **FR-004**: Tests MUST force each task that can lose the reason to notice the expiry first: the
  voice relay on both endpoints, and the work on a request on the Test page. They MUST fail before
  the fix and pass after it.
- **FR-005**: No waiting time, in the runtime or in a test, may be made longer for this.
- **FR-006**: The change MUST keep the first reason where it is noticed and use it when the
  connection is closed. It MUST NOT add a state or a setting.

### Not part of this change

- New close codes, reasons or texts
- When a session expires, and the goodbye before the limits

## Success Criteria

- **SC-001**: With each task from FR-004 forced to be first, every run closes with 4401
  `session_expired`.
- **SC-002**: The test from the issue passes 50 times in a row on a busy machine.
- **SC-003**: The existing tests of a lost authority and a failed voice model pass unchanged.

## Assumptions

- **The runtime is corrected, not only the test.** The issue prefers this if the change is small.
  A trial on a copy corrected both tasks with a few lines and no new state.

Visual decision: nothing visual is added; the Test page keeps its messages
Diagram decision: not required
