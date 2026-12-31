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

## What was observed

The part that can win is the **voice relay**: the background task that reads the events of the
voice model (GPT-Live).

1. The session expires, and the relay is the first to check it.
2. The relay treats the expiry like a failed voice model and marks the session as ended. The
   reason is lost there.
3. If another part checks next, it finds an ended session: 4403 `session_terminal`. If the relay
   itself finishes first, the client gets 4502 `model_unavailable`.

With this order forced on the unchanged runtime, 11 of 12 trial runs reached the end of the
session. 7 closed with 4403, 4 with 4502 and none with 4401. The twelfth stopped earlier because
the trial sent its `ping` before the expiry. Without the forced order, 150 of 150 runs on a busy
machine passed, so repeating the test alone doesn't prove a fix.

The [failed run](https://github.com/PerfectThymeTech/allegro/actions/runs/52892886595) fits this
order, but its log doesn't name the task. The issue doesn't mention the 4502.

## User Scenarios & Testing

### User Story 1 - The right reason for an expired session (Priority: P1)

As a tester, I want an expired voice test to say that it expired, so that I start a new one
instead of looking for a missing permission or a broken voice model.

**Independent Test**: Let a session expire, force each part to notice it first, and compare the
close code and the reason.

**Acceptance Scenarios**:

1. **Given** an open voice session, **When** it expires and the voice relay notices it first,
   **Then** it closes with 4401 `session_expired`.
2. **Given** an open voice session, **When** it expires and any other part notices it first,
   **Then** it closes with 4401 `session_expired`.
3. **Given** an expired voice session, **When** the client sends a `ping`, **Then** it gets no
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

### User Story 3 - A reliable test (Priority: P2)

As a maintainer, I want the test of expired sessions to give the same result every time, so that
it doesn't throw a pull request out of the merge queue.

**Independent Test**: Run the test 50 times in a row on a busy machine.

**Acceptance Scenarios**:

1. **Given** a busy machine, **When** the test runs 50 times in a row, **Then** it passes each time.

### Edge Cases

- Another failure happens close to the expiry: [NEEDS CLARIFICATION: Q2, which reason wins]
- The evaluation's caller voice has the same relay: [NEEDS CLARIFICATION: Q1, is it included]
- The service ends a call with a goodbye at the idle or time limit: unchanged.

## Requirements

### Functional Requirements

- **FR-001**: A voice session of the Test page that ended because it expired MUST close with 4401
  and the reason `session_expired`, whichever part of the runtime notices the expiry first.
- **FR-002**: A `ping` MUST NOT keep an expired session alive or get a `pong`.
- **FR-003**: A session that ended for another reason before it expired MUST keep today's close
  code and reason.
- **FR-004**: A test MUST force the voice relay to notice the expiry first. It MUST fail before
  the fix and pass after it.
- **FR-005**: No waiting time, in the runtime or in a test, may be made longer for this.

### Not part of this change

- New close codes, reasons or texts
- When a session expires, and the goodbye before the limits

## Success Criteria

- **SC-001**: With the voice relay forced to be first, every run closes with 4401
  `session_expired`.
- **SC-002**: The test from the issue passes 50 times in a row on a busy machine.
- **SC-003**: The existing tests of a lost authority and a failed voice model pass unchanged.

## Assumptions

- **The runtime is corrected, not only the test.** The issue prefers this if the change is small.
  The reason is lost in one place, so a small change is expected. If the plan shows otherwise,
  the issue's second way applies: only the test becomes independent of the order.

Visual decision: nothing visual is added; the Test page keeps its messages
Diagram decision: not required
