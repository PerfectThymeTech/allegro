# Feature Specification: Calls hold when the database is a little slower

**Issue**: [#762](https://github.com/PerfectThymeTech/allegro/issues/762)

**Observed behavior**: The capacity test of #735 holds five voice calls at once. When its database
answers 0.1 seconds slower than in `int`, sound arrives up to 10 seconds late and most or all calls
end early. In `int`, one write in a hundred already takes that long.

**Expected behavior**: All five calls hold, and the sound stays on time. Sound doesn't wait for the
database while a confirmed state is known. A confirmed refusal still ends a call at once, and a call
ends as silent only if the caller really was silent.

**Causes**, each one checked in the issue with a small change:

1. Sound waits for a read of its own whenever any call of this copy is writing, which is almost always
   the case with five calls. The pieces wait one after the other and pile up.
2. Each piece of the caller's words waits until "the caller is still there" is stored. If that write
   fails for 1 second, the whole call ends.
3. All calls write one shared record. The calls of one copy don't know about each other, so their
   changes collide and are repeated.

```sdd-scope
{
  "repair": true,
  "expected": "With a slower database and a write always going on, no piece of sound waits for a read while a confirmed state younger than 5 seconds is known, and failed writes of the silence clock don't end a call whose caller speaks.",
  "source": {
    "kind": "spec",
    "revision": "commit:b85d670625c2b4af1864839971464e55b932aa5b",
    "reference": "specs/709-slow-state-read/spec.md#FR-005",
    "authority": "The approved spec of feature 709 says that the last confirmed state counts for 5 seconds so that the sound doesn't stop. marvinbuss approved it in pull request 710."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear sound that is late or cut off today."},
    "intentChanged": {"value": "yes", "fact": "Feature 709 lets sound wait up to 0.3 seconds for the store and lets every failed write end the call. Issue 762 changes both rules."},
    "interaction": {"value": "no", "fact": "No page, text or control changes. Calls that would have been cut off go on."},
    "interface": {"value": "no", "fact": "Messages between browser, console and runtime, their codes and the log entries keep their form and meaning."},
    "data": {"value": "no", "fact": "The form of the stored record stays. The silence clock is written less often, with the same fields."},
    "access": {"value": "no", "fact": "Sign-in, roles, permits and the number of slots are untouched."},
    "security": {"value": "yes", "fact": "A check can act on a confirmed state of up to 5 seconds without asking the store first. In a quiet text conversation, a withdrawal stored elsewhere can be noticed later than today."},
    "privacy": {"value": "no", "fact": "No content is read, logged or stored in addition."},
    "breaking": {"value": "no", "fact": "Every call that works today still works, and no setting or message changes."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted beyond the normal release of a slot."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior. The stored record keeps its form."}
  }
}
```

**Feature Branch**: `copilot/fix-sound-piling-issue` | **Created**: 2027-01-02 | **Status**: Draft

**Input**: "Calls end and their sound piles up when the database is a little slower"

**Restores**: FR-001 and FR-005 of [feature 709](../709-slow-state-read/spec.md#functional-requirements):
a slow store doesn't end a running call, and its sound doesn't stop.

Diagram decision: not required in this spec. The plan decides about the maintained diagrams.

## Clarifications

### Session 2027-01-02

- Q1: May checks for text and around an agent's tool call also use a known state of up to 5 seconds? → A: yes, the same rule everywhere (FR-001, FR-008). Answered by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/768#issuecomment-8308307179).
- Q2: Should the call go on if the caller speaks but the silence clock can't be stored until its stored limit has passed? → A: yes, as long as the store still confirms the call. All other limits stay (FR-005). Answered by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/768#issuecomment-8308307179).
- Q3: How is the limit of 200 ms checked? → A: CI checks that all five calls hold and 99 % of the sound is at most 1 second late. A recorded run on a named computer shows the 200 ms (SC-001). Answered by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/768#issuecomment-8308307179).
- Q4: Should a late answer of this copy's own write count only if nothing else has changed the record since? → A: yes. With an equal time, a written state only replaces the state that it started from (FR-002). Answered by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/768#issuecomment-8309220651).
- Q5: Should one limit of 10 seconds count for the whole sweep that releases old slots? → A: yes, for all its steps. What is left over is released by the next sweep (FR-009). Answered by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/768#issuecomment-8309220651).
- The limit in SC-006 is 140 lines instead of the 120 of the issue, so that there is room for findings of the reviews. Set by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/768#issuecomment-8309220651).
- Both assumptions shown with these questions were confirmed in the same comment: a failed write of the silence clock never ends a call, whatever caused it (FR-006), and the 200 ms count in both directions (SC-001).

## Words used here

- **Copy**: one running instance of the conversation runtime. It carries several calls.
- **Known state**: the newest state that the store confirmed to this copy, by a read or by an
  accepted write of its own.
- **Confirmed refusal**: a confirmed state says that the call must end: released, fenced, owned
  by another copy, stopped, or its time is over.
- **Silence clock**: the stored time until which the caller may stay silent.

## User Scenarios & Testing

Acceptance scenarios: Each story below lists its own. Together they cover sound next to constant writes, answers in the wrong order, refusals, failed writes of the silence clock, real silence, and changes that meet each other.

### User Story 1 - Hear and be heard on time (Priority: P1)

As a caller, I want the sound to stay on time when the service's database is a little slow, so
that I can talk normally and am not cut off.

**Why this priority**: It is the failure that was measured, and it hits all calls at once.

**Independent Test**: Hold five calls for 30 seconds with a database that is 0.1 seconds slower.

**Acceptance Scenarios**:

1. **Given** five voice calls and a database that is 0.1 seconds slower, **When** they run for
   30 seconds, **Then** all five hold and the sound meets SC-001.
2. **Given** a known state younger than 5 seconds and a write that is always going on, **When** sound
   arrives, **Then** no piece of it waits for a read.
3. **Given** a known state older than half a second, **When** many pieces of sound arrive, **Then** one
   read runs next to them, and no second one starts before it is over.

### User Story 2 - Not taken for silent (Priority: P1)

As a caller who is speaking, I want the call to go on even if the service can't store that I'm
still there, so that I'm not cut off in the middle of a sentence.

**Why this priority**: Today one failed write of this kind ends the whole call.

**Independent Test**: Let this write fail three times in a row while the caller speaks.

**Acceptance Scenarios**:

1. **Given** a caller who speaks, **When** storing the silence clock fails three times in a row,
   **Then** the call goes on, and the silence is counted from the last words.
2. **Given** the same call, **When** the caller then really stays silent, **Then** the call ends as
   silent after the usual time, counted from the last words.
3. **Given** a caller who speaks without a pause, **When** 10 seconds pass, **Then** the silence clock
   is written at most every 2 seconds, and the conversation doesn't wait for it.

### User Story 3 - End at once when the call may not go on (Priority: P1)

As the operator, I want a confirmed refusal to end a call at once, so that faster sound doesn't
weaken this protection.

**Why this priority**: The repair must not keep calls alive that must stop.

**Independent Test**: Confirm a refusal, then let an older answer arrive.

**Acceptance Scenarios**:

1. **Given** a running call, **When** a read or a write shows a confirmed refusal, **Then** the call ends
   at once.
2. **Given** two answers that arrive in the wrong order, **When** the older one arrives last, **Then** it
   doesn't replace the newer one, and a refusal in the newer one still counts.

### Edge Cases

- No state younger than 5 seconds is known: the check waits for the store and ends the call by the
  limits of feature 709.
- Two answers carry the same time: the one that arrives later must never undo a confirmed write of this
  copy or hide a refusal.
- The read next to the sound fails: the sound goes on with the known state until it is 5 seconds old.
- The last words fall between two writes of the silence clock: they still count.
- Writing the silence clock shows a confirmed refusal: the call ends, as with every refusal.
- A change waits for its turn behind a slow one: the waiting counts toward its own time limit.
- Another copy changed the record: the change is repeated from the new state, as today.

## Requirements

### Functional Requirements

- **FR-001**: While a known state younger than 5 seconds exists, sound in both directions MUST NOT wait
  for the store. If that state is older than half a second, it MUST be read again next to the sound,
  with at most one such read at a time in a copy. The same MUST hold for the checks of text and the
  checks around an agent's tool call (Q1).
- **FR-002**: Of two confirmed states, the one with the later stored time MUST count, whether it came
  from a read or from a write of this copy. An older state MUST NOT replace a newer one. With equal times, a
  written state MUST only replace the state that it started from (Q4).
- **FR-003**: A confirmed refusal MUST end the call as soon as this copy knows it, as in feature 709.
- **FR-004**: While the caller speaks, the silence clock MUST be written at most every 2 seconds and next
  to the conversation. A failed write MUST NOT end the call, and the next words MUST try again.
- **FR-005**: A call MUST end as silent only if the caller was silent for the agreed time, counted from
  the last words. If the stored limit has passed but this copy knows of later words, the call MUST go
  on as long as the store still confirms it (Q2). All other time limits of the call stay.
- **FR-006**: FR-004's rule that a failed write doesn't end the call MUST hold for every renewal
  of the silence clock: while an answer is prepared or spoken, for simulated callers, before the
  question whether the caller is still there, and for a message in a text conversation.
- **FR-007**: Changes of one copy to the shared record MUST run one after the other and start from the
  newest known state. After a confirmed write, the copy MUST NOT read the record again. A conflict
  with another copy MUST be repeated as today.
- **FR-008**: The rules MUST hold for voice calls, simulated callers and text conversations.
- **FR-009**: The start of a call, a handover, the work of an agent and the end MUST keep their time
  limits. The sweep that releases old slots MUST have one limit of 10 seconds for all its steps (Q5).
  There MUST be no new setting and no change in the form of the stored record.
- **FR-010**: Maintained documents that describe the check, the silence clock or the writes MUST
  describe the new rules. Documents of other features stay as they are.

## Success Criteria

### Measurable Outcomes

- **SC-001**: With a database that is 0.1 seconds slower, five of five calls hold for 30 seconds, and
  99 % of the sound in each direction is at most 200 ms late. A recorded run on a named computer shows
  this. CI checks that all five calls hold and that 99 % of the sound is at most 1 second late (Q3).
- **SC-002**: In an automated test with a write that is always going on, no piece of sound waits
  for a read. The test fails before the change.
- **SC-003**: In an automated test with two answers in the wrong order, the older one never
  replaces the newer one.
- **SC-004**: In an automated test, the silence clock fails three times in a row while the caller speaks.
  The call goes on, and it ends as silent only after the usual time from the last words.
- **SC-005**: The tests of feature 709 stay and pass.
- **SC-006**: The change adds at most 140 lines of product code.

## Assumptions

- The capacity test of #735 is used if its pull request is merged when implementation starts.
  Otherwise a smaller test with a slow stand-in for the database shows SC-001.
- "Silent" keeps its meaning: what counts as words, and how long a caller may stay silent, don't change.
- Every other failed write, such as the start of work or a handover, still ends what it ends today.

## Out of scope

- More than five calls at once, and one record for all calls: step 2 of the plan in #732.
- A higher limit of calls.
- Why the database is sometimes slower.
