# Feature Specification: A stopped voice call always ends as stopped

**Issue**: [#329](https://github.com/PerfectThymeTech/allegro/issues/329)

**Observed behavior**: A caller stops a working voice call and, now and then,
receives an error (`upstream_unavailable`, `model_unavailable`) instead of the
normal end. The call is also recorded as a lost connection, although its usage
record says `stopped`.

**Expected behavior**: A caller who stops a call always gets `ended` with the
code `stopped`, and the call is not recorded as a failure.

```sdd-scope
{
  "repair": true,
  "expected": "A caller who stops a voice call receives ended with code stopped, and the call is not recorded as a failure.",
  "source": {
    "kind": "contract",
    "revision": "11c6d0256fa644a1bf6c956393f272e735900399",
    "reference": "specs/008-allegro-platform-hardening/contracts/voice-session.md#server-control-messages",
    "authority": "Merged voice session contract of feature 008: ended with code stopped is the tester's own stop, and error is for failures and broken connections."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the runtime's choice between two documented results changes, when a stop and its own side effects coincide."},
    "intentChanged": {"value": "no", "fact": "The voice session contract and issue 329 already require stopped for the caller's own stop."},
    "interaction": {"value": "no", "fact": "The Test page keeps its controls, texts and layout; it already shows a stopped call."},
    "interface": {"value": "no", "fact": "Messages, fields, codes and close codes stay as documented."},
    "data": {"value": "no", "fact": "No stored field or format changes; a stopped call no longer gets a false failure value."},
    "access": {"value": "no", "fact": "Sign-in, roles and admission checks are untouched."},
    "security": {"value": "no", "fact": "The stop still blocks all further output first; no trust boundary or validation changes."},
    "privacy": {"value": "no", "fact": "No caller content is newly kept, sent or logged."},
    "breaking": {"value": "no", "fact": "Clients already handle ended with code stopped as the normal end."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten beyond the existing end of a call."},
    "irreversible": {"value": "no", "fact": "Reverting the runtime change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-voice-call-error`

**Created**: 2026-12-26

**Status**: Draft

**Input**: "[Bug]: Stopping a voice call can end in an error instead of
"stopped" (intermittent test_remarks_fill_the_wait failure)"

**Restores**: the `ended` and `error` rows of the
[voice session contract](../008-allegro-platform-hardening/contracts/voice-session.md#server-control-messages).

## User Scenarios & Testing

### User Story 1 - Stop a call without a false error (Priority: P1)

As a tester, when I stop my voice call, I want to see that it stopped, so that
I don't look for a fault that doesn't exist.

**Why this priority**: It is the only story. The false error misleads testers
and operators, and it makes the test suite fail at random.

**Independent Test**: Make the voice service connection report its end at the
same moment as the handled stop, and check the last message and the recorded
result of the call.

**Acceptance Scenarios**:

1. **Given** a working voice call, **When** the caller stops it and the voice
   service connection ends as a result at the same moment, **Then** the last
   message is `ended` with code `stopped` and the call records no failure.
2. **Given** a working voice call, **When** the caller's stop is handled at the
   same moment as the end of the service's own goodbye, **Then** the code is
   `stopped`.
3. **Given** a voice call, **When** the voice service connection fails and the
   caller has not stopped the call, **Then** the caller still gets the error and
   the failure is still recorded.

### Edge Cases

- **The connection fails just before the stop is handled.** If the failure ends
  the call first, it stays an error. If both are noticed at the same moment, the
  caller's stop decides.
- **The browser disconnects or sends an invalid message.** This is not a stop.
  It is reported as today, ahead of other failures.
- **The end cannot be delivered, or cleanup fails after a stop.** This is
  handled as today; it is not hidden.

## Requirements

### Functional Requirements

- **FR-001**: When the caller's stop has been handled, the call MUST end with
  `ended` and code `stopped`, whatever else finishes or fails at the same
  moment, including the service's own goodbye.
- **FR-002**: A call that ends as in FR-001 MUST NOT be recorded as a failed
  call or a lost connection.
- **FR-003**: A failure that ends the call before a stop is handled, a lost
  browser connection and an invalid client message MUST keep their current
  result, order and records.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In a test that forces the coincidence, the call ends as `stopped`
  every time. The same test ends in the error before the correction.
- **SC-002**: The test named in the issue passes in 50 consecutive runs under
  processor load, with no retry and no longer wait added to it.
- **SC-003**: All existing voice call tests pass unchanged.

## Assumptions

- The issue says "always", so a stop also wins over a goodbye that finishes at
  the same moment (scenario 2). Today the goodbye's code wins that tie.
- Out of scope: new messages or codes, the Test page, retries, longer waits, and
  how voice service failures are detected.
