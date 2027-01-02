# Feature Specification: One slow read of the stored state doesn't end a running call

**Issue**: [#709](https://github.com/PerfectThymeTech/allegro/issues/709)

**Observed behavior**: In the recorded run of 2 January in `int` (run 115, R19, 20 calls), the
call "E2E 04 Noisy street" ended with an error in the middle of its third answer. A real
caller would have been cut off without a word. The log only says `test.slot` with
`failure: state_store`. Nothing names the cause.

**Expected behavior**: The call goes on with the last confirmed state while the check is
tried again. It ends only if no check succeeds for 5 seconds. A confirmed refusal still ends
it at once. The log says why a check was repeated or why the call ended.

**Cause**: While a call runs, the runtime checks the shared state about once per second, and
again for sound and answers. A single check that takes longer than about a second, or fails,
ends the whole call. A call of three minutes makes about 180 of these checks.

```sdd-scope
{
  "repair": true,
  "expected": "A slow or failed read of the stored state doesn't end a running call. The call ends only when no check has succeeded for 5 seconds, or at once after a confirmed refusal, and the log names the cause.",
  "source": {
    "kind": "contract",
    "revision": "commit:66caffc04bce40d15a38a5b0bafd120083a17349",
    "reference": "specs/002-multimodal-agent-management/contracts/conversation.md#service-boundary-and-admission",
    "authority": "The implemented contract of feature 002 says that the runtime rechecks the slot and its owner at every action and output and at most every second. It predates the gate ledger and doesn't say what happens when a check gets no answer. Issue 709 states the new rule."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Calls that end with an error today go on, and operators see a new entry in the log."},
    "intentChanged": {"value": "yes", "fact": "Until now a check without an answer ended the call within about a second, and an existing test expects that."},
    "interaction": {"value": "no", "fact": "No page, text or control changes. A call that would have been cut off goes on."},
    "interface": {"value": "yes", "fact": "The log gets a documented entry for a repeated check and names the cause when a call ends. Messages between browser, console and runtime stay."},
    "data": {"value": "no", "fact": "The stored state is only read. Its form and every write stay as they are."},
    "access": {"value": "no", "fact": "Sign-in, roles, permits and the number of slots are untouched."},
    "security": {"value": "yes", "fact": "While the store doesn't answer, a running call acts on the last confirmed state for up to 5 seconds instead of about one. A withdrawal stored elsewhere in this time is noticed later."},
    "privacy": {"value": "no", "fact": "No content is read, logged or stored in addition. The log gets only fixed codes and a duration."},
    "breaking": {"value": "no", "fact": "Every call that works today still works, and no existing log entry or message changes its meaning."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted beyond the normal release of a slot."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous limit."}
  }
}
```

**Feature Branch**: `copilot/fix-slow-read-state-error` | **Created**: 2027-01-02 | **Status**: Draft

**Input**: "One slow read of the stored state ends a running call"

**Restores**: the calls that the once-per-second check of
[feature 002](../002-multimodal-agent-management/contracts/conversation.md#service-boundary-and-admission)
should only watch over, not cut off.

## Words used here

- **Check**: the runtime reads the shared state to see whether a call may go on.
- **Disturbance**: the time from the first check that gets no answer, or an error, until the
  next one that succeeds.
- **Confirmed refusal**: the check got an answer, and it says that the call must end.

## User Scenarios & Testing

### User Story 1 - Hear the whole answer (Priority: P1)

As a caller, I want my call to go on when the service's database is slow for a moment, so
that I'm not cut off in the middle of an answer.

**Why this priority**: It is the failure that was seen.

**Independent Test**: In a running call, make one check slow and another one fail. Listen to
the answer until its end.

**Acceptance Scenarios**:

1. **Given** a running voice call in which an answer is being spoken, **When** one check is
   slow, **Then** the call goes on and the caller hears the whole answer.
2. **Given** the same call, **When** one check fails, **Then** the same happens.
3. **Given** a running text conversation or a simulated caller, **When** one check is slow or
   fails, **Then** the answer arrives completely.
4. **Given** a disturbance, **When** no check succeeds for 5 seconds, **Then** the call ends as
   `authority_unavailable`, and its slot is released.

### User Story 2 - End at once when the call may not go on (Priority: P1)

As the operator, I want a call to end at once when its right to go on is gone, so that the
new patience doesn't keep calls alive that must stop.

**Why this priority**: The repair must not weaken this protection.

**Independent Test**: Make one check slow, then let the next one report each refusal in turn.

**Acceptance Scenarios**:

1. **Given** a check that was slow, **When** the repeated check says that the slot was
   released, is fenced or belongs to another owner, **Then** the call ends at once.
2. **Given** a disturbance, **When** the call is stopped or its time is over, **Then** it ends
   at once, without waiting for the store.
3. **Given** a running call, **When** the identity of the workload changed, **Then** the call
   ends at once.

### User Story 3 - See the cause in the log (Priority: P2)

As the operator, I want the log to name why a check was repeated or a call ended, so that I
don't have to guess.

**Why this priority**: The cause of the observed failure is still unknown because of this gap.

**Independent Test**: Cause a slow check, a failed check and a disturbance of 5 seconds, and
read the log.

**Acceptance Scenarios**:

1. **Given** a check that had to be repeated, **When** one succeeds again, **Then** the log has
   one line with the duration and the cause: slow, or refused by the store.
2. **Given** a call that ends because no check succeeded, **When** I read the log, **Then** it
   names the same cause.
3. **Given** an error of the store with a text, **When** the line is written, **Then** it
   contains neither this text nor anything from the conversation.

### Edge Cases

- Several parts of one call check at the same time, for example the sound and the
  once-per-second check: they share one disturbance, with one end and one line.
- The disturbance ends and another one begins: the 5 seconds begin anew.
- The repeated checks alternate between slow and failed: the line names the cause of the
  last one.
- The call ends for another reason during a disturbance: it ends for that reason. The line
  about the repeated check is still written.
- No state has been confirmed yet: nothing can go on with it, so the limits of a start apply.
- The caller interrupts during a disturbance: sound of the interrupted answer is still
  dropped, as today.

## Requirements

### Functional Requirements

- **FR-001**: A slow or failed check MUST NOT end a running call. The call goes on with the
  last confirmed state, and the check is tried again right away.
- **FR-002**: If no check succeeds for 5 seconds, the call MUST end as `authority_unavailable`,
  and its slot MUST be released as today.
- **FR-003**: A confirmed refusal MUST end the call at once, also during a disturbance as soon
  as it is known: the slot was released, is fenced or belongs to another owner, the call was
  stopped, its time is over, or the identity of the workload changed.
- **FR-004**: The rules MUST hold for voice calls, text conversations and simulated callers.
- **FR-005**: Sound that is already on its way to the caller MUST NOT wait for a repeated
  check.
- **FR-006**: Starts, writes and the work of an agent MUST keep their time limits. A tool or a
  request to the model still begins only after the store has confirmed it.
- **FR-007**: The log MUST have one line for each disturbance of a call, with its duration and
  its cause (slow, or refused by the store).
- **FR-008**: If a call ends because of a disturbance, the log MUST name the same cause.
- **FR-009**: These lines MUST contain only fixed codes and numbers: no content, no text from
  the store and no identifiers beyond those that log entries carry today.
- **FR-010**: Maintained documents that describe the check, its limit or the log entries MUST
  describe the new rule. Documents of other features stay as they are.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Automated tests with one slow and one failed check in a running call hear or read
  the whole answer, in each of the three kinds of calls. They fail before the change.
- **SC-002**: In an automated test without a successful check, the call ends as
  `authority_unavailable` after 5 seconds, at most one second later, and the slot is free.
- **SC-003**: Automated tests show for each confirmed refusal after a slow check that the call
  ends with the next answer of the store, without waiting for the 5 seconds.
- **SC-004**: For each of these tests the log names the right cause, in exactly one line for
  each disturbance.

## Assumptions

- "One line when a check had to be repeated" means one line for each disturbance, not one for
  each attempt, because its duration is only known at the end.
- 5 seconds is a fixed value, not a setting. It stays far below the 20 seconds after which
  another replica takes over the slots of a silent one.

## Open questions

These points wait for an answer in [questions.md](questions.md): an agent's own check that
fails (Q1), a check of the identity that gets no answer (Q2), and the moment from which the
5 seconds count (Q3).

## Out of scope

- A second attempt for writes.
- The time limits at the start of a call.
- Why the store was slow on 2 January.
