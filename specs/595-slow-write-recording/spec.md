# Feature Specification: One slow write no longer ends a recording

**Feature Branch**: `copilot/fix-storage-timeout-issue`

**Issue**: #595

**Created**: 2026-12-30

**Status**: Draft

**Input**: [One slow write to the storage ends a recording](https://github.com/PerfectThymeTech/allegro/issues/595): 1 of 45 test calls recorded in `int` on 30 December has only part of its sound, because one write to the storage took too long.

**Observed today**: a write to the storage gets two seconds. If one write is slower or fails, the recording ends there, although the call goes on and the storage works again a moment later. The page then says "This recording is incomplete".

**Expected**: a recording survives a short fault of the storage and is complete. If the storage stays away, the recording ends as incomplete, as today. The call never waits for it.

```sdd-scope
{
  "repair": false,
  "expected": "A recording survives a short fault of the storage with all its sound, each part stored exactly once and in order, and the call never waits for it",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "People who play a recording get the whole call where they get only a part today"},
    "intentChanged": {"value": "yes", "fact": "FR-007 of spec 122 lets slow storage end a recording as incomplete, and its design forbids repeating a write with an unknown result; this feature repeats it safely for a bounded time"},
    "interaction": {"value": "no", "fact": "No page, text or control changes; the sentence about an incomplete recording stays"},
    "interface": {"value": "no", "fact": "No request or answer between the applications changes, and a stored recording keeps its format"},
    "data": {"value": "no", "fact": "The stored recording keeps its content, format, owner and expiry"},
    "access": {"value": "no", "fact": "Who can record, play and delete recordings stays the same"},
    "security": {"value": "no", "fact": "The runtime keeps its right to add to recordings and gets no right to read them"},
    "privacy": {"value": "yes", "fact": "The handling of raw sound changes: more of it waits in memory, and for longer, up to 3 MiB for each recording, for the call and up to 15 seconds after it. No additional sound is recorded or stored"},
    "breaking": {"value": "no", "fact": "Stored recordings stay playable, and a recording without a fault is written as before"},
    "destructive": {"value": "no", "fact": "Nothing stored is changed or deleted"},
    "irreversible": {"value": "no", "fact": "The change can be rolled back without converting stored recordings"}
  }
}
```

Acceptance scenarios: new cases for a slow write, a failed write, a write that arrived without an answer, a lasting fault and a fault near the end of the call, listed under the user stories below.

Visual decision: no visual change. The player and its one sentence for an incomplete recording stay as they are.

Diagram decision: not required

## Clarifications

### Session 2026-12-30

- Q: How long may the storage be unavailable during a call before the recording ends as incomplete? → A: 30 seconds for each fault, with about 3 MB of waiting sound per call. (Q1, covers FR-002, FR-004; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8208033255))
- Q: How long may the runtime keep writing the remaining sound after the call has ended? → A: 15 seconds, as today. A longer fault at the end of a call leaves the recording incomplete. (Q2, covers FR-007; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8208033255))
- Q: Should a fault that the recording survived be visible to Operations? → A: Yes, as one line in the existing log, with its duration and reason. No new alert, page or setting. (Q3, covers FR-008; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8208033255))
- Q: How large may the change be? → A: Small: one place repeats a write with its position as the condition, with the tests of SC-001 and SC-002. (covers FR-001, FR-003; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8208033255))

- Q: What happens to a write that is still under way shortly before the 15 seconds after the call are over? → A: It may use all of the 15 seconds and is cancelled then. (covers FR-007; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8212697277))
- Q: Does the longer time of the sound in memory change how sensitive data is handled? → A: Yes, so the track is Enhanced and the plan names exposure, failure, cost and recovery. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/597#issuecomment-8212697277))

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A short fault leaves the recording complete (Priority: P1)

Someone records a test call. The storage is slow or fails for a moment. Afterwards the whole call can be played.

**Why this priority**: this is the reported bug.

**Independent Test**: record a call, let one write fail or time out, and compare the stored sound with the sound of the call.

**Acceptance Scenarios**:

1. **Given** a recorded call, **When** one write takes too long and the storage works again within 30 seconds, **Then** the recording goes on and is complete.
2. **Given** a recorded call, **When** one write fails and the storage works again within 30 seconds, **Then** the recording goes on and is complete.
3. **Given** a write that arrived although its answer didn't, **When** the runtime repeats it, **Then** its sound is in the recording once.
4. **Given** a short fault while the recording is being created, **When** the storage works again within 30 seconds, **Then** the recording holds the call from its beginning.
5. **Given** several short faults in one call with working storage between them, **When** the call ends, **Then** the recording is complete.
6. **Given** a fault that the recording survived, **When** Operations reads the log, **Then** one line names its duration and reason, and no alert is raised.

---

### User Story 2 - A lasting fault ends only the recording (Priority: P1)

The storage stays away. The recording ends as incomplete, and the call goes on.

**Why this priority**: the call matters more than its recording, and the memory for waiting sound has to stay bounded.

**Independent Test**: keep the storage unavailable for longer than 30 seconds, and check the call, the recording and the memory.

**Acceptance Scenarios**:

1. **Given** a recorded call, **When** the storage stays unavailable for longer than 30 seconds, **Then** the recording ends as incomplete, the part stored before can be played, and the reason is in the log as today.
2. **Given** any fault of the storage, **When** the caller and the agent talk, **Then** the timing of the call is the same as without a recording.
3. **Given** a fault that repeating can't cure, such as a refused right or a deleted recording, **When** a write fails with it, **Then** the recording ends at once.
4. **Given** the call ends during a fault, **When** the storage works again soon enough to write the rest within 15 seconds after the call, **Then** the recording is complete; otherwise it is incomplete.

### Edge Cases

- A repeated write and its slow first attempt both reach the storage: only one of them counts.
- The storage works again, but much sound is waiting: it is written in order, and new sound isn't lost while the recording catches up.
- All calls that a replica can record at once have a fault together: the memory stays within its bound.
- The replica stops during a fault: the recording is incomplete, as today.
- The call reaches the limit of 10 minutes during a fault: the limit still applies, and the waiting sound is written within the time for the remaining writes.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Repeat**: If a write of a recording takes too long or fails for a reason that can pass, the runtime MUST repeat it until it succeeds or the allowed time is over. This covers creating the recording and every later write.
- **FR-002 Allowed time**: The allowed time for one fault MUST be 30 seconds, counted from the first failed attempt.
- **FR-003 Exactly once**: Every part of the sound MUST be stored once and in order, also if a write arrived without an answer. If the runtime can't tell whether a write arrived, it MUST end the recording as incomplete rather than risk doubled or missing sound.
- **FR-004 Keep the sound**: Sound of the call that arrives during a fault MUST wait in memory for the allowed time and keep its place on the clock of the call. The memory MUST have a fixed limit for each recording.
- **FR-005 Lasting fault**: After the allowed time, at the limit of the memory, or after a fault that repeating can't cure, the recording MUST end as incomplete with its reason in the log, as today.
- **FR-006 No effect on the call**: A fault, a repeated write or waiting sound MUST NOT delay, drop or end the call.
- **FR-007 After the call**: Remaining sound MUST be written within 15 seconds after the call, as today, also during a fault.
- **FR-008 Operations**: For each fault that a recording survived, the existing log MUST get one line with its duration and reason. There is no new alert, page or setting. The line MUST NOT contain sound, text of the call or personal data.
- **FR-009 Documentation**: The documents and runbooks that describe the limits, failures and alerts of recordings MUST match the new behavior.

### Key Entities

- **Recording**: the stored sound of one call. It is complete or incomplete, and only its unwritten end can be missing.
- **Fault**: the time from the first failed attempt of a write until the storage accepts it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In tests with one slow write, one failed write and one write that arrived without an answer, every recording is complete, and no part of its sound is doubled or missing.
- **SC-002**: In a test with storage that stays unavailable, the recording ends as incomplete no later than 30 seconds after the first failed attempt, and the call goes on.
- **SC-003**: The timing of the sound of a call is the same with and without a fault of the storage.
- **SC-004**: With faults in all recordings that a replica can make at once, the waiting sound stays within the documented limit.

## Assumptions

- The allowed time counts for each fault, not for the whole call. It starts again after a write succeeded.
- Only the runtime that records a call writes to its recording. So nothing else can move the end of the recording between two attempts.
- Recordings that are already incomplete stay incomplete; their missing sound was never stored.
- The limits of a call and of a stored recording stay as they are, and so does the number of recordings at once.
- This changes one part of [feature 122](../122-test-voice-recordings/spec.md): slow storage (its FR-007) ends a recording only after the allowed time. Its files stay as they are.
