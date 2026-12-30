# Feature Specification: The log keeps the result of a simulated caller's side

**Issue**: [#576](https://github.com/PerfectThymeTech/allegro/issues/576)

**Observed behavior**: The runtime logs one event `evaluation.caller_voice` for the
caller's side of each simulated voice call. In `int` it is always `failure` with the
reason `failed`: 12 of 12 calls since 29 December, also calls whose caller reached its
goal.

**Expected behavior**: The event says how the call ended. If the console ended it with
`stop`, or the time limit was reached, the event is `success`, also if the connection is
already gone when the runtime says goodbye.

**Cause**: The console sends `stop` and closes the connection at once. The runtime notes
`stopped` and then tries to send `ended`. That fails, and the failed goodbye replaces the
result.

**Effect**: Nobody can tell from the log or a dashboard whether the caller's side works,
and a real failure isn't visible among the false ones. Calls, transcripts, scores and
recordings aren't affected.

```sdd-scope
{
  "repair": true,
  "expected": "When the console ended the call with stop or the time limit was reached, the event of the caller's side is success with the reason stopped or time_limit, also if the connection is gone before ended was sent. Every other ending stays a failure.",
  "source": {
    "kind": "contract",
    "revision": "commit:5f81a56ff78713084dd65421cf1f6a0c043459af",
    "reference": "specs/363-voice-callers/contracts/caller-voice.md#ws-v1evaluationcaller-voice-runtime",
    "authority": "The implemented contract of feature 363 names stop and the time limit as the regular endings of the caller's side. Issue 576 states how the log must show them."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the result in the runtime's own log event and the goodbye of a call that is already over change."},
    "intentChanged": {"value": "no", "fact": "The contract of feature 363 already treats stop and the time limit as regular endings."},
    "interaction": {"value": "no", "fact": "No page, text or control changes."},
    "interface": {"value": "no", "fact": "The messages, the event and its allowed reasons exist already and stay the same."},
    "data": {"value": "no", "fact": "No stored field, format or allowed value changes."},
    "access": {"value": "no", "fact": "Sign-in, permits and roles are untouched."},
    "security": {"value": "no", "fact": "No check changes, and the voice session is still closed before the goodbye."},
    "privacy": {"value": "no", "fact": "The event keeps its codes, counts and durations. No content is added."},
    "breaking": {"value": "no", "fact": "The console closes without waiting for the goodbye, so it works as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-caller-voice-logging` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "Every simulated voice call is logged as failed on the caller's side"

**Restores**: the endings in the
[contract of the caller's side](../363-voice-callers/contracts/caller-voice.md) of
feature 363.

## User Scenarios & Testing

### User Story 1 - The log shows which calls failed (Priority: P1)

As an operator, I want the event to say how the caller's side really ended, so that I can
see a real failure.

**Why this priority**: It is the whole repair.

**Independent Test**: End a simulated call, let the connection be gone before the
goodbye, and read the event.

**Acceptance Scenarios**:

1. **Given** the console ended the call with `stop`, **When** the connection is gone
   before `ended` was sent, **Then** the event is `success` with the reason `stopped`.
2. **Given** the time limit was reached, **When** the connection is gone before `ended`
   was sent, **Then** the event is `success` with the reason `time_limit`.
3. **Given** the connection breaks without `stop`, **When** the call ends, **Then** the
   event is `failure` with the reason `disconnected`, as today.
4. **Given** the voice model fails, **When** the call ends, **Then** the event is
   `failure` with the reason `failed`, as today.

### Edge Cases

- The connection is open but takes the goodbye too slowly: the result stays, and the
  runtime closes the connection normally instead of with an error.
- The runtime is shut down during the goodbye: the result stays.
- Closing the voice session fails unexpectedly after the end of the call: the event stays
  `failure`, as today, because this is a real fault of the runtime.

## Requirements

### Functional Requirements

- **FR-001**: If the console ended the call with `stop` or the time limit was reached,
  the event MUST be `success` with the reason `stopped` or `time_limit`, whether or not
  the goodbye reaches the console.
- **FR-002**: Every other ending MUST stay a `failure` with the same reason as today.
- **FR-003**: A console that is still connected MUST get `ended` and a normal close, as
  today. If it takes the goodbye too slowly, the close MUST be normal too.

## Success Criteria

### Measurable Outcomes

- **SC-001**: The automated tests with a connection that is gone before the goodbye show
  `success` for `stop` and for the time limit. Both fail before the change.
- **SC-002**: The automated tests cover the scenarios 3 and 4 and the first two edge
  cases, and the existing tests of the caller's side pass.

## Assumptions

- `docs/conversation-endpoints.md` says that the log has the result, the number of turns
  and the duration. That stays true and needs no change.
- Events that are already in the log aren't corrected.

## Out of scope

- The console: it still closes without waiting for the goodbye.
- Dashboards, alerts and new log fields.
