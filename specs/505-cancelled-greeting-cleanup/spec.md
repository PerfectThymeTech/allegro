# Feature Specification: A call stopped after a cancelled greeting ends cleanly

**Issue**: [#505](https://github.com/PerfectThymeTech/allegro/issues/505)

**Observed behavior**: A greeting that takes too long is cancelled. If the call
is stopped soon after, it can report that its cleanup is pending although
nothing runs anymore.

**Expected behavior**: Such a call reports `complete` once everything is closed.

**Cause**: Before the greeting's request is sent, the service notes it in the
shared record and reads the record back. If the greeting's time ends between
the two, the note stays there as unfinished, but no part of the service still
takes care of it. The stop finds the note and reports `pending` at once.

**Evidence**:

- Reproduced each time when the service was held up for more than the test's
  0.3 seconds between writing and reading back (3 of 3 runs). As in the failed
  run, the stop reported `pending` at once and no request was running.
- The failed run fits this: its greetings were cancelled about 0.3 seconds late,
  so the service was held up. Its log doesn't name the open item, so the cause
  of that one run is very likely but not proven.
- 60 runs under load and 200 runs with random delays between steps did not show
  the fault.

```sdd-scope
{
  "repair": true,
  "expected": "A voice call that is stopped shortly after its greeting was cancelled reports cleanup complete once everything is closed, also when the greeting's time ended while its request was being recorded. No time limit gets longer.",
  "source": {
    "kind": "manual",
    "revision": "65c1d83a59ee358bbe1a8e03afa1b7c2ad946d61",
    "reference": "docs/conversation-endpoints.md#voice-endpoint",
    "authority": "Maintained description of the voice endpoint: a normal end sends ended, and cleanupStatus is complete once the slot is released. Issue #505 asks for this after a cancelled greeting."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only how the conversation service finishes a cancelled request differs, and what one load test expects."},
    "intentChanged": {"value": "no", "fact": "The documented end of a call stays. The service meets it in one more case."},
    "interaction": {"value": "no", "fact": "No control, text or spoken line changes. The existing pending message only stops appearing without a reason."},
    "interface": {"value": "no", "fact": "Messages, fields, codes and settings stay as documented."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "Ownership checks stay, and a request that may have been sent is still never treated as unsent."},
    "privacy": {"value": "no", "fact": "No new data is stored or logged."},
    "breaking": {"value": "no", "fact": "Clients receive an existing value."},
    "destructive": {"value": "no", "fact": "Nothing is deleted that isn't deleted today."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-cleanup-status-reporting` | **Created**: 2026-12-28 | **Status**: Draft

**Input**: "A voice session stopped right after a cancelled greeting can report
\"cleanup pending\""

**Restores**: The documented end of a voice call in
[Conversation endpoints](../../docs/conversation-endpoints.md#voice-endpoint):
`cleanupStatus` is `complete` once the slot is released.

## Clarifications

### Session 2026-12-28

Decided in a
[comment on pull request #506](https://github.com/PerfectThymeTech/allegro/pull/506#issuecomment-8162382153)
that answers `P505C1`. Copilot decided all three points under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
of @marvinbuss and posted them from his account. They aren't personal decisions
of his.

- Q1: Should this issue also correct a stop that interrupts the cleanup of a
  cancelled greeting? → Yes, both gaps are corrected here, each with one focused
  test (option A). The stop waits for this cleanup within its existing limit.
- Q2: Should the correction apply to every model and tool request that is
  cancelled at this moment? → Yes, because they share the code (option A). Voice
  connections stay as they are. The limit recorded for #396 is gone, and the
  research of this feature says so.
- Q3: What should the load test expect when a greeting is cancelled before its
  request was sent? → Each greeting was either sent, or withdrawn cleanly before
  it was sent, and both together are five (option A). All five calls must report
  `complete`.

## User Scenarios & Testing

### User Story 1 - The end of a call is reported correctly (Priority: P1)

As a tester, I want a stopped call to say that it is cleaned up when nothing is
left, so that I can start the next one right away.

**Independent Test**: Let the greeting's time end between writing and reading
back its note, then stop the call.

**Acceptance Scenarios**:

1. **Given** a greeting whose time ended while its request was being noted,
   **When** the tester stops the call, **Then** it reports `complete` and its
   slot is free.
2. **Given** a greeting whose request was sent and still runs, **When** the
   tester stops the call, **Then** it reports `pending` until that request has
   finished, as today.
3. **Given** a cancelled greeting whose note is still being finished, **When**
   the tester stops the call, **Then** the stop waits for that within its
   existing limit and reports `complete`.
4. **Given** a shared record that can't be reached, **When** the existing time
   limit passes, **Then** the call reports `pending`, as today.

### Edge Cases

- The note was never written: there is nothing to finish, and nothing is changed.
- The tester stops the call while the cancelled greeting is still being
  finished. A slow shared record makes this reproducible: `pending` in 2 of 2
  runs, `complete` in 2 of 2 with a fast one. The stop waits for it (FR-005).
- A model or tool request during the call is cancelled at the same moment: its
  note is finished too, so the next request of that kind isn't refused.

## Requirements

### Functional Requirements

- **FR-001**: When a model or tool request, such as the one for a greeting, is
  cancelled while it is being noted in the shared record, the service MUST finish
  its note, also if the request's own time has already passed. Voice connections
  stay as they are.
- **FR-002**: A request that may have been sent MUST NOT be finished as unsent.
- **FR-003**: Existing time limits MUST NOT get longer, and there MUST be no new
  setting.
- **FR-004**: The load test MUST require `complete` for all five calls. Each
  greeting MUST have been either sent, or withdrawn cleanly before it was sent,
  and both together MUST be five. The test MUST NOT repeat itself.
- **FR-005**: A stop MUST NOT interrupt the cleanup of a cancelled model request
  that was never sent. It MUST wait for that cleanup within its existing limit.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Two focused tests, one per gap, fail before the correction and pass
  with it: one lets a request's time end between writing and reading back, the
  other stops a call while a cancelled request is still being finished.
- **SC-002**: The load test passes when the service is held up for longer than
  the greeting's time at that moment. Before the correction it fails with the
  result of the failed run.

## Assumptions

- Other causes of a pending cleanup, such as a voice connection that doesn't
  confirm its end, stay as they are.
- The size stays as the issue asks: the standard path with one or two tasks.
