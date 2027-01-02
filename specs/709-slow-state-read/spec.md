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
    "interface": {"value": "yes", "fact": "The log gets a documented entry for a repeated check and names the cause when a call ends. Messages between browser, console and runtime keep their form and their codes. A call that ends this way now always gives the existing reason authority_unavailable, where a voice call could give another one."},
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

Q1 to Q3: @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104). Q11, Q12 and the rule for a
fresh state: @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295871524).

- Q: When an agent's own check fails once while it prepares an answer, should it be repeated
  within the time the agent already has? → A: Yes. The agent gets no extra time, and the call
  ends if no check succeeds for 5 seconds (Q1, FR-001, FR-006).
- Q: When the identity of the workload can't be checked because the sign-in service doesn't
  answer, should the call go on for up to 5 seconds? → A: Yes, like a slow store. The log names
  the sign-in service as the cause (Q2, FR-001, FR-003, FR-007).
- Q: Should the 5 seconds count from the first check that gets no answer? → A: Yes, from the
  start of the first check that is slow or fails (Q3, FR-002).
- Q: Which cause does the log name when the connection to the store breaks or its answer can't
  be read? → A: Refused by the store, because every failed read that wasn't slow counts as
  refused (agent decision Q4).
- Q: What happens to an answer that the caller interrupts during a disturbance? → A: The same as
  at any other time: the parts that weren't sent yet are dropped. Sound that was already on its
  way is played today too (agent decision Q9).
- Q: What if the model is silent in a text conversation while a check is repeated? → A: The
  conversation doesn't wait for the model: it ends after the 5 seconds, or at once after a
  refusal or a stop (Q11, FR-002, FR-003).
- Q: Which reason does a call give if the 5 seconds end while an agent is working? → A:
  `authority_unavailable`, as everywhere. Other failures of an agent keep their message (Q12,
  FR-002).
- Q: Do a tool and a request to the model need a new read each time? → A: No, because the time
  to the answer is a target of its own
  ([#596](https://github.com/PerfectThymeTech/allegro/issues/596)). A state that the store
  confirmed less than half a second ago is enough while no check is being repeated (change by
  @marvinbuss, FR-006).
- Q: Does a refusal still count if it arrives after the answer of a later read? → A: Yes. A slot
  that was released, fenced or taken over never comes back to the same call, so the call ends
  whenever it learns this. Only a read from before the call says nothing about it
  ([Q13](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8296216055), FR-003).

## Words used here

- **Check**: the runtime reads the shared state to see whether a call may go on. In voice calls
  and for simulated callers, the check once per second also verifies the identity of the
  workload, that is, of the management app that opened the connection.
- **Disturbance**: the time from the start of the first check that is slow or fails until the
  next one that succeeds.
- **Slow** or **refused by the store**: a read was slow if no answer came within its limit. Every
  other failed read counts as refused: an error, a broken connection or an unreadable answer.
- **Confirmed refusal**: the check got an answer, and it says that the call must end.

## User Scenarios & Testing

Acceptance scenarios: Each story below lists its own. Together they cover a slow and a failed check in all three kinds of calls, each refusal, the end after 5 seconds and the log.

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
3. **Given** a running call, **When** the identity of the workload changed, is wrong or has
   expired, **Then** the call ends at once.
4. **Given** a running call, **When** the sign-in service gives no answer while the identity is
   checked, **Then** the call goes on as with a slow store, and ends after 5 seconds without a
   successful check.

### User Story 3 - See the cause in the log (Priority: P2)

As the operator, I want the log to name why a check was repeated or a call ended, so that I
don't have to guess.

**Why this priority**: The cause of the observed failure is still unknown because of this gap.

**Independent Test**: Cause a slow check, a failed check and a disturbance of 5 seconds, and
read the log.

**Acceptance Scenarios**:

1. **Given** a check that had to be repeated, **When** one succeeds again, **Then** the log has
   one line with the duration and the cause: slow, refused by the store, or no answer from the
   sign-in service.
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
- A text conversation was quiet for longer than 5 seconds because the model was thinking, and
  the next check is slow: the 5 seconds begin with this check.
- The model is silent in a text conversation while a check is being repeated: the conversation
  still ends after the 5 seconds, or at once after a refusal or a stop.
- An agent's check fails shortly before the time of the agent is over: the agent's time limit
  ends the work as today, even if the 5 seconds aren't over yet.
- The store answers again but the sign-in service doesn't, or the other way round: a check
  succeeds only if both parts do, so the 5 seconds go on.
- The caller interrupts during a disturbance: it has the same effect as at any other time. The
  parts of the answer that weren't sent yet are dropped (agent decision Q9).
- Two reads overlap, and the one that began first is the last to answer: if it says that the slot
  was released, is fenced or belongs to another owner, the call ends at once.

## Requirements

### Functional Requirements

- **FR-001**: A slow or failed check MUST NOT end a running call. The call goes on with the
  last confirmed state, and the check is tried again right away.
- **FR-002**: If no check succeeds for 5 seconds, counted from the start of the first check that
  was slow or failed, the call MUST end as `authority_unavailable`, also while an agent works or
  the model is silent, and its slot MUST be released as today.
- **FR-003**: A confirmed refusal MUST end the call at once, also during a disturbance as soon
  as it is known: the slot was released, is fenced or belongs to another owner, the call was
  stopped, its time is over, or the identity of the workload changed, is wrong or has expired.
  No answer from the sign-in service is not a refusal: FR-001 and FR-002 apply.
- **FR-004**: The rules MUST hold for voice calls, text conversations and simulated callers.
- **FR-005**: Sound that is already on its way to the caller MUST NOT wait for a repeated
  check.
- **FR-006**: Starts, writes and the work of an agent MUST keep their time limits. In a running
  call, an agent's own check that fails MUST be repeated within the time that the agent already
  has. A tool or a request to the model MUST begin without a new read if the store confirmed
  the call less than half a second ago and no check is being repeated. Otherwise it MUST wait
  for a check that succeeds, which is then enough, however much of its limit it used. A healthy
  call MUST NOT read the store more often than today.
- **FR-007**: The log MUST have one line for each disturbance of a call, with its duration and
  its cause (slow, refused by the store, or no answer from the sign-in service).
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
- **SC-005**: In an automated test of a healthy call, a tool and a request to the model that find
  a state less than half a second old cause no read for their check.

## Assumptions

- "One line when a check had to be repeated" means one line for each disturbance, not one for
  each attempt, because its duration is only known at the end.
- 5 seconds is a fixed value, not a setting. It stays far below the 20 seconds after which
  another replica takes over the slots of a silent one.

## Out of scope

- A second attempt for writes.
- The time limits at the start of a call.
- Why the store was slow on 2 January.
