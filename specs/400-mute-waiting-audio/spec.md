# Feature Specification: Mute works while audio is still waiting to be sent

**Issue**: [#400](https://github.com/PerfectThymeTech/allegro/issues/400)

**Observed behavior**: Pressing **Mute** in a voice test can end the test with
"Failed / Unavailable". On a slow connection this happens often.

**Expected behavior**: **Mute** mutes at once, and the test goes on.

**Cause**: The page ends the test when a piece of audio is still waiting to be
sent at the press. That audio was recorded before the press, while the
microphone was on, so it may be sent.

```sdd-scope
{
  "repair": true,
  "expected": "Mute silences the microphone at once and the voice test goes on; audio recorded before the press may still leave for 2 seconds, and audio recorded after it is never sent.",
  "source": {
    "kind": "spec",
    "revision": "commit:3f9c96aeacab990b3d52a070664f01bd1283d205",
    "reference": "specs/132-test-lab-conversation/spec.md#FR-004",
    "authority": "Approved and merged spec of issue 132: both mutes act locally without losing transcripts."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the voice test page of the management app changes; the runtime and real callers do not."},
    "intentChanged": {"value": "no", "fact": "FR-004 of spec 132 already requires a mute that acts locally. The maintainer decided that one sentence of its contract was wrong."},
    "interaction": {"value": "no", "fact": "Controls, texts, layout, focus and announcements stay the same; the press now does what the button says."},
    "interface": {"value": "no", "fact": "Messages, audio frames and their order on the connection stay as the runtime expects them."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "No trust boundary or validation changes."},
    "privacy": {"value": "no", "fact": "Only audio recorded while the microphone was on is sent; audio recorded after the press never is."},
    "breaking": {"value": "no", "fact": "No setting, message or limit that others rely on changes."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-mute-functionality-bug` | **Created**: 2026-12-27 | **Status**: Draft

**Input**: "[Bug]: Mute can end a voice test when audio is still waiting to be sent", and the
[maintainer's decisions](https://github.com/PerfectThymeTech/allegro/issues/400#issuecomment-8131227886)

**Restores**: FR-004 of [`specs/132-test-lab-conversation`](../132-test-lab-conversation/spec.md).

**Replaces** one sentence of that feature's
[contract](../132-test-lab-conversation/contracts/test-lab.md), under *Controls
and admission*, without editing its directory (constitution, principle XIII):

- Before: "Retain fail-safe stops for queued unsafe capture."
- Now: "Mute stops capture at once. Audio already waiting at the press may still
  leave; the test stops only if it is still waiting after 2 seconds."

## User Scenarios & Testing

### User Story 1 - Mute without losing the test (Priority: P1)

As an editor who tests an agent by voice, I want **Mute** to mute the microphone
on any connection, so that my test goes on.

**Independent Test**: Press **Mute** in a voice test with and without audio
waiting, and compare what is sent and whether the test goes on.

**Acceptance Scenarios**:

1. **Given** nothing is waiting, **When** I press **Mute**, **Then** the
   microphone is muted and the test goes on.
2. **Given** audio is waiting, **When** I press **Mute** and the audio leaves
   within 2 seconds, **Then** the microphone is muted at once, all of that audio
   is sent in order, and the test goes on.
3. **Given** audio is waiting, **When** I press **Mute** and the audio is still
   waiting after 2 seconds, **Then** the test ends with "Failed / Unavailable".
4. **Given** I pressed **Mute**, **When** the microphone delivers audio recorded
   after the press, **Then** that audio is never sent.

### Edge Cases

- The assistant speaks while I mute: messages that the page sends after the
  press don't count as waiting audio.
- I unmute within the 2 seconds: new audio follows the waiting audio in order.
- I press **Mute** again within the 2 seconds: the earlier limit still applies.
- The runtime discards the waiting audio itself within the 2 seconds: the test
  goes on.
- The test ends within the 2 seconds: nothing more happens when they are over.

## Requirements

### Functional Requirements

- **FR-001**: **Mute** MUST mute the microphone at once, whether or not audio is
  waiting, and MUST NOT by itself end the test.
- **FR-002**: Audio recorded before the press that is already waiting MUST be
  sent completely and in order.
- **FR-003**: Audio recorded after the press, until the next unmute, MUST never
  be sent.
- **FR-004**: The test MUST end as "Failed / Unavailable" if what was waiting at
  the press is still waiting 2 seconds later, and not earlier because of the wait.
- **FR-005**: Every control that mutes the microphone MUST follow these rules:
  **Mute**, the mic button and the Space key.

## Success Criteria

### Measurable Outcomes

- **SC-001**: One test table with the four scenarios fails without the
  correction and passes with it.
- **SC-002**: The existing browser tests press **Mute** at any moment, without
  first waiting until nothing is queued, and pass.

## Assumptions

- "Push to talk" in the issue means the mic button and the Space key. The page
  has no separate button to hold, and both already use the same function as **Mute**.
- The existing stop for a connection that is far behind (more than 32 KB
  waiting) stays.
- Out of scope: the runtime, **Mute replies** and calls by real callers.
