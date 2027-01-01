# Feature Specification: A cancelled voice start frees its test slot at once

**Issue**: [#702](https://github.com/PerfectThymeTech/allegro/issues/702)

**Observed behavior**: Someone starts a voice conversation, and the start is cancelled or
its call ends at one short moment: the runtime has just stored that it will try to reach
the voice service, but hasn't tried yet. The test slot of this person then stays held for
about 20 to 30 seconds. A new start in this time is refused, because a test is supposedly
still running.

**Expected behavior**: The slot is free again as after every other failed start, and the
same person can start again at once.

**Cause**: The stored attempt is known only to the step that stored it. If this step is
interrupted, it forgets the attempt, and the cleanup can't close it. The runtime already
takes such an attempt back for the model, for tools and for the second voice attempt of a
start ([#696](https://github.com/PerfectThymeTech/allegro/issues/696)). Only the first
voice attempt is left out.

**Effect**: Rare, because the moment is short. Found by reading the code, and then shown in
a test. Not seen in `int`.

```sdd-scope
{
  "repair": true,
  "expected": "A voice start that is cancelled, or whose call ends, right after its first attempt was stored frees its slot through the normal close instead of the sweep. The same person can start again at once.",
  "source": {
    "kind": "manual",
    "revision": "commit:6705ac283c0dec8a4c7cc79b314041baa3451cb5",
    "reference": "docs/runbooks/scaling.md#L102",
    "authority": "In the revision above, this row of the maintained runbook says for a failed voice start: released by the close, within 10 seconds. Issue 702 states that a cancelled start and an ended call count as well."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the step of the runtime that stores an attempt changes."},
    "intentChanged": {"value": "no", "fact": "The runbook already promises the release by the close after a failed voice start."},
    "interaction": {"value": "no", "fact": "No page, text or control changes. A refusal that was wrong no longer appears."},
    "interface": {"value": "no", "fact": "Addresses, messages, close codes, reasons and log events stay the same."},
    "data": {"value": "no", "fact": "The stored record of a slot keeps its fields. The attempt is closed in the way that already exists for other attempts."},
    "access": {"value": "no", "fact": "Sign-in, roles and the limits of one test per person and five slots are untouched."},
    "security": {"value": "no", "fact": "Only an attempt that was never sent is taken back, and only by the owner that stored it. No trust boundary changes."},
    "privacy": {"value": "no", "fact": "No content is read, logged or stored in addition."},
    "breaking": {"value": "no", "fact": "Every start that works today still works."},
    "destructive": {"value": "no", "fact": "Nothing is deleted beyond the normal release of the slot."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-voice-start-cancellation` | **Created**: 2027-01-01 | **Status**: Draft

**Input**: "A voice start that is cancelled at the wrong moment keeps its test slot for up to 30 seconds"

**Restores**: the row "Voice start fails" in
[Slot release after a failure](../../docs/runbooks/scaling.md#slot-release-after-a-failure).

## User Scenarios & Testing

### User Story 1 - Start again at once (Priority: P1)

As a person who tests an agent by voice, I want to start again right after a start was
cancelled, so that I don't have to wait for a test that isn't running.

**Why this priority**: It is the whole repair.

**Independent Test**: Interrupt a voice start right after its first attempt was stored,
then start again as the same person.

**Acceptance Scenarios**:

1. **Given** a voice start whose first attempt was just stored, **When** the start is
   cancelled, **Then** the close frees the slot, no connection to the voice service is
   opened, and the next start of the same person works.
2. **Given** the same moment, **When** the call ends, **Then** the same happens.
3. **Given** a voice start that nobody interrupts, **When** it runs, **Then** it works as
   before.

### Edge Cases

- The start is cancelled before the attempt is stored: nothing has to be taken back, and
  the slot is freed as today.
- The store doesn't answer, so it's unknown whether the first attempt was stored: it is
  treated like every other attempt in this case. The runtime tries to take it back until
  the time limit of the attempt ends. After that, the sweep frees the slot as today.

## Requirements

### Functional Requirements

- **FR-001**: If a voice start is cancelled after its first attempt was stored and before
  it was sent, the runtime MUST take the attempt back, so that the close frees the slot.
- **FR-002**: The same MUST hold if the call has ended at this moment.
- **FR-003**: An attempt that was taken back MUST NOT open a connection to the voice
  service.
- **FR-004**: Starts that work, attempts for the model and for tools, and the second voice
  attempt MUST behave as before.

## Success Criteria

### Measurable Outcomes

- **SC-001**: An automated test interrupts a start in both ways. Each time the close frees
  the slot, not the sweep, and the same person starts again. Both cases fail before the
  change.
- **SC-002**: The existing tests of attempts, voice starts and slot releases pass
  unchanged.

## Assumptions

- "At once" means by the close, which the runbook limits to 10 seconds. Usually it takes
  less than a second.

## Out of scope

- The pause and the rules of the second attempt (#696).
- The times of the sweep, and new settings or log events.
