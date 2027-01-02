# Feature Specification: One slow read of the stored state doesn't end a running call

**Issue**: [#709](https://github.com/PerfectThymeTech/allegro/issues/709)

**Observed behavior**: In the recorded run of 2 January in `int` (run 115, R19, 20 calls), the
call "E2E 04 Noisy street" ended with an error in the middle of its third answer. A real
caller would have been cut off without a word. The log only says `test.slot` with
`failure: state_store`. Nothing names the cause.

**Expected behavior**: The call goes on with the last confirmed state while the check is
tried again. It ends only when the last successful check is 5 seconds ago. A confirmed refusal
still ends it at once. The log names the cause.

**Cause**: While a call runs, the runtime checks the shared state about once per second, and
again for sound and answers. A single check that takes longer than about a second, or fails,
ends the whole call. A call of three minutes makes about 180 of these checks.

```sdd-scope
{
  "repair": true,
  "expected": "A slow or failed read of the stored state doesn't end a running call. The call ends only when its last successful check is 5 seconds ago, or at once after a confirmed refusal, and the log names the cause.",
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
    "interface": {"value": "yes", "fact": "The log gets one documented entry, which names the cause of a disturbance. Messages between browser, console and runtime keep their form, codes and reasons."},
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

## Clarifications

### Session 2027-01-02

@marvinbuss replaced the first design with a smaller one in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8298159838). His five points
are the requirements below. Of the earlier answers, these still count:

- Q: When an agent's own check fails once while it prepares an answer, should it be repeated
  within the time the agent already has? → A: Yes, for at most 5 seconds and without extra time
  ([Q1](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104), FR-006).
- Q: When the identity of the workload can't be checked because the sign-in service doesn't
  answer, should the call go on for up to 5 seconds? → A: Yes, like a slow store
  ([Q2](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104), FR-001, FR-003).
- Q: Which cause does the log name when the connection to the store breaks or its answer can't
  be read? → A: Refused by the store, because every failed read that wasn't slow counts as
  refused (agent decision Q4).

Replaced or dropped: Q3 (the 5 seconds now count from the last success), Q5, Q6, Q8, Q9, Q11 to
Q15 and the rule for a fresh state before a tool.

## Words used here

- **Check**: the runtime reads the shared state to see whether a call may go on. In voice calls
  and for simulated callers, a check once per second also verifies the identity of the
  workload, that is, of the management app that opened the connection.
- **Last confirmed state**: what the store said in the newest successful read, or accepted in the
  newest successful write, of this replica.
- **Disturbance**: the time from the start of the first check once per second that is slow or
  fails until the next one that succeeds.
- **Confirmed refusal**: the check got an answer, and it says that the call must end.

## User Scenarios & Testing

Acceptance scenarios: Each story below lists its own. Together they cover a slow and a failed check, each refusal, the end after 5 seconds and the log.

### User Story 1 - Hear the whole answer (Priority: P1)

As a caller, I want my call to go on when the service's database is slow for a moment, so
that I'm not cut off in the middle of an answer.

**Why this priority**: It is the failure that was seen.

**Independent Test**: In a running call, make one check slow and another one fail. Listen to
the answer until its end.

**Acceptance Scenarios**:

1. **Given** a running voice call in which an answer is being spoken, **When** one check is
   slow or fails, **Then** the call goes on and the caller hears the whole answer.
2. **Given** the same call, **When** the store gives no answer for 3 seconds, **Then** the sound
   goes on.
3. **Given** a running call, **When** its last successful check is 5 seconds ago, **Then** the
   call ends as `authority_unavailable`, and its slot is released.

### User Story 2 - End at once when the call may not go on (Priority: P1)

As the operator, I want a call to end at once when its right to go on is gone, so that the
new patience doesn't keep calls alive that must stop.

**Why this priority**: The repair must not weaken this protection.

**Independent Test**: Make one check slow, then let the next one report a refusal.

**Acceptance Scenarios**:

1. **Given** a check that was slow, **When** the next answer says that the slot was released, is
   fenced or belongs to another owner, or that the identity is wrong, **Then** the call ends at once.
2. **Given** a disturbance, **When** the time of the call is over, **Then** it ends without an
   answer of the store.

### User Story 3 - See the cause in the log (Priority: P2)

As the operator, I want the log to name why a check was repeated or a call ended, so that I
don't have to guess.

**Why this priority**: The cause of the observed failure is still unknown because of this gap.

**Independent Test**: Cause a slow check, a failed check and a disturbance of 5 seconds, and
read the log.

**Acceptance Scenarios**:

1. **Given** a disturbance, **When** it is over or the call ends, **Then** the log has one line with
   the cause, the seconds and the outcome.
2. **Given** an error of the store with a text, **When** the line is written, **Then** it
   contains neither this text nor anything from the conversation.

### Edge Cases

- The call ends for another reason during a disturbance: it ends for that reason, and the line
  says that the call ended.
- Nothing has been confirmed for 5 seconds: a failed check of sound or other output ends the
  call as today.
- The store answers again but the sign-in service doesn't, or the other way round: the check once
  per second succeeds only if both do.
- An agent's time is over before its check succeeds: the agent's time limit ends the work as today.

## Requirements

### Functional Requirements

- **FR-001**: If the check once per second is slow or gets no answer, from the store or from the
  sign-in service, the call MUST go on, and the check MUST be tried again after 0.25 seconds.
- **FR-002**: When the last successful check is 5 seconds ago, the next one that is slow or fails
  MUST end the call as `authority_unavailable`, and its slot MUST be released as today.
- **FR-003**: A confirmed refusal MUST end the call at once, also during a disturbance as soon
  as it is known: the slot was released, is fenced or belongs to another owner, the call was
  stopped, its time is over, or the identity of the workload is wrong.
- **FR-004**: The rules MUST hold for voice calls and simulated callers. In a text conversation,
  which has no check once per second, FR-003, FR-005 and FR-006 apply.
- **FR-005**: If the check of sound or other output fails, the last confirmed state MUST count as
  long as it is less than 5 seconds old. While there is such a state, this check MUST wait for the
  store at most 0.3 seconds, so that the sound doesn't stop.
- **FR-006**: Starts, writes and the work of an agent MUST keep their time limits. In the work of
  an agent, a failed read MUST be repeated every 0.25 seconds within the time that the work already
  has, for 5 seconds at most. A healthy call MUST NOT read the store more often than today.
- **FR-007**: The check once per second MUST write one log line when a disturbance is over or the
  call ends during it: the cause (slow, refused by the store, or sign-in service), the seconds and
  the outcome. No other check writes this line.
- **FR-008**: The line MUST contain only fixed codes and numbers: no content, no text from
  the store and no identifiers beyond those that log entries carry today.
- **FR-009**: Maintained documents that describe the check, its limit or the log entries MUST
  describe the new rule. Documents of other features stay as they are.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In automated tests with one slow and one failed check in a voice call and for a
  simulated caller, the whole answer arrives. They fail before the change.
- **SC-002**: In an automated test without a successful check, the call ends as
  `authority_unavailable` 5 to 6.5 seconds after its last successful check, and the slot is free.
- **SC-003**: Automated tests show that a confirmed refusal after a slow check ends the call
  with the next answer of the store.
- **SC-004**: For each disturbance in these tests, the log has exactly one line with the right cause.

## Limits that stay

- **Text conversations** go on after a bad check only while the last confirmed state is less than
  5 seconds old. This replica reads the state at least every 5 seconds for its own upkeep, so that is
  almost always the case. They write no line in the log.
- **A withdrawal** that is stored elsewhere during a disturbance takes effect up to about 6 seconds
  later than it was stored, instead of about one or two.
- **A write** that fails still ends the call.

## Assumptions

- 5 seconds is a fixed value, not a setting. It stays far below the 20 seconds after which
  another replica takes over the slots of a silent one.

## Out of scope

- A second attempt for writes.
- The time limits at the start of a call.
- Why the store was slow on 2 January.
