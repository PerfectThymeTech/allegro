# Feature Specification: Allegro gets quiet at once when the caller starts to speak

**Issue**: #603

```sdd-scope
{
  "repair": false,
  "expected": "In a voice test in Test Lab, the page lowers Allegro's volume within about 0.2 s after the caller starts to speak. If the voice model stops, the answer ends as today. If not, the volume goes back up smoothly and nothing of the answer is lost.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers hear a lower volume when they speak while Allegro speaks."},
    "intentChanged": {"value": "yes", "fact": "Today Allegro keeps its full volume until the voice model stops. Lowering it before that is new."},
    "interaction": {"value": "yes", "fact": "The sound of a voice test changes. No text, control or layout changes."},
    "interface": {"value": "no", "fact": "The messages between the page and the service stay the same, and there is no new setting."},
    "data": {"value": "no", "fact": "Nothing is stored, and what is recorded stays the same."},
    "access": {"value": "no", "fact": "Sign-in, roles and who may test are untouched."},
    "security": {"value": "no", "fact": "No permission, secret or trust boundary changes."},
    "privacy": {"value": "no", "fact": "The page uses the microphone level that it already computes. The level isn't sent, stored or logged."},
    "breaking": {"value": "no", "fact": "Other clients of the voice connection and the previous test page keep their behavior."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous sound."}
  }
}
```

**Feature Branch**: `copilot/feature-allegro-quiet-immediately`

**Created**: 2026-12-30

**Status**: Draft

**Input**: "[Feature]: Allegro gets quiet at once when the caller starts to speak"

## What happens today

- When a caller interrupts, Allegro goes on at full volume until the voice model has
  noticed. In the test calls of 30 December this took 0.7 to 4.1 seconds (#596, step 4).
- **What the page already knows:** how loud the microphone is and when Allegro is heard.
  It shows "Hearing you" about 60 ms after the caller gets loud enough (#585).
- **What the page doesn't know:** whether the voice model took the sound for an
  interruption. The service sends no message about it. The model just goes silent, and
  the page plays that silence. A change of the service isn't part of this feature, so for
  the page "confirmed" means: Allegro's sound has ended.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Interrupt Allegro and be heard at once (Priority: P1)

A tester speaks while Allegro speaks. Allegro gets quieter almost at once, and then
stops when the voice model stops.

**Why this priority**: The long wait at full volume is the problem of the issue.

**Independent Test**: Let Allegro speak, feed a made-up microphone signal, and measure
when the volume goes down.

**Acceptance Scenarios**:

1. **Given** Allegro is heard, **When** the caller starts to speak, **Then** Allegro's
   volume is lower within 0.2 s, without a message from the server.
2. **Given** the volume is lower, **When** the voice model stops, **Then** the answer ends
   as today, and Allegro's next answer starts at full volume.

### User Story 2 - A short sound doesn't cost the answer (Priority: P1)

A tester says "mm-hm" or coughs while Allegro speaks. Allegro gets quieter for a moment
and comes back smoothly.

**Why this priority**: Without it, every small noise would spoil an answer.

**Independent Test**: Feed a short made-up sound while Allegro speaks. Check the volume
and that the whole answer is played.

**Acceptance Scenarios**:

1. **Given** the volume is lower after a short sound, **When** the voice model goes on,
   **Then** the volume rises smoothly to full once the caller has been quiet for 0.6 s,
   without a jump.
2. **Given** the same, **Then** every part of the answer is played once and in order.
3. **Given** the volume is lower and the noise goes on, **When** 5 s have passed, **Then**
   the volume rises to full all the same.

### User Story 3 - Nothing changes when nobody interrupts (Priority: P2)

A tester uses loudspeakers, mutes the microphone or mutes Allegro. All of it works as today.

**Why this priority**: A false alarm would make every answer quiet.

**Independent Test**: Play Allegro with its own sound faintly in the microphone, then with
the microphone muted, then with **Mute sound** on.

**Acceptance Scenarios**:

1. **Given** Allegro's own sound comes back through the microphone as an echo, **When**
   nobody speaks, **Then** the volume stays full.
2. **Given** the microphone is muted, **When** there is any sound in the room, **Then** the
   volume stays full.
3. **Given** the volume is lower, **When** the tester mutes the microphone, **Then** the
   volume goes back to full.
4. **Given** **Mute sound** is on, **When** the caller speaks and stops, **Then** Allegro
   stays silent. **When** it is turned off again, **Then** Allegro is heard as usual.

### Edge Cases

- **Allegro starts while the caller still speaks**, for example with its own "mm-hm": the
  volume isn't lowered. Only a caller who starts while Allegro is heard lowers it.
- **Pauses between the caller's words**: the volume doesn't go up and down with each word.
- **A second sound while the volume rises**: it goes down again from where it is.
- **Allegro pauses for a moment between two sentences**: up to 0.6 s isn't a confirmed
  interruption, so the volume stays as it is.
- **A television or other steady noise**: it lowers the volume at most once, for 5 s, until
  the noise has stopped.
- **Handover to another agent, end or lost connection**: as today. A new voice test starts
  at full volume.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Quieter at once**: In a voice test in Test Lab, the page MUST lower Allegro's
  volume within 0.2 s after the caller starts to speak while Allegro is heard. It MUST NOT
  wait for the server.
- **FR-002 How quiet**: The lowered volume MUST be about a fifth of the full volume, each
  time (Q1).
- **FR-003 Stop**: When the voice model stops, the answer MUST end as today. Allegro counts
  as stopped after 0.6 s without sound. What it says after that MUST start at full volume (Q6).
- **FR-004 Go on**: When the voice model doesn't stop, the volume MUST go back to full
  smoothly as soon as the caller has been quiet for 0.6 s. It MUST go back after 5 s at the
  latest, even if the sound goes on (Q2). After those 5 s it MUST stay full until the caller
  has been quiet for 0.6 s and starts again (Q5).
- **FR-005 Nothing lost**: No part of the answer may be dropped, repeated or reordered
  because of the lower volume. Allegro MUST go on speaking meanwhile, so some words are
  played at the lower volume (Q3).
- **FR-006 No false alarm**: Allegro's own sound from the loudspeaker MUST NOT lower the
  volume. While Allegro is heard, the caller MUST be clearly louder than for "Hearing you"
  to lower it (Q4). A softer caller interrupts as today.
- **FR-007 Mute sound**: While **Mute sound** is on, Allegro MUST stay silent, whatever the
  caller does. The volume of the device MUST NOT be changed.
- **FR-008 Muted microphone**: While the microphone is muted, the volume MUST NOT be
  lowered. Muting it MUST end a lowered volume.
- **FR-009 Others unchanged**: The service, the voice model, what is recorded, the measured
  times, the status words, the previous test page and simulated calls MUST stay as they are.
- **FR-010 Nothing kept**: The page MUST NOT send, store or log that it lowered the volume.
- **FR-011 Documentation**: The maintained documentation MUST say when the volume goes down
  and up.

### Visual design

Visual decision: nothing visible changes. The status keeps its words and order from #585,
so it says "Speaking" while Allegro is still heard, also at the lower volume.

Diagram decision: not required

There are only two volumes, and the requirements say what leads from one to the other.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In a browser test with a made-up microphone signal, the volume is lower at
  most 0.2 s after the signal starts.
- **SC-002**: In that test, the volume rises 0.6 s after a short sound has ended, or 5 s
  after it was lowered if the sound goes on. The page has played every piece of the answer
  once and in order.
- **SC-003**: In a test in which the voice goes silent after the caller speaks, the answer
  ends as today and the next one starts at full volume.
- **SC-004**: With an echo of Allegro's own voice, with a muted microphone, and with
  **Mute sound** on, the tests find no change from today.
- **SC-005**: The existing tests of the voice status, the previous test page and the voice
  connection pass with the same expectations. Only the stand-in for the browser's sound may
  learn to change the volume smoothly (Q7).

## Assumptions

- Only Test Lab changes, as the issue says. The previous test page shares the playback but
  keeps its behavior.
- A loud noise can lower the volume for a moment. The issue accepts this for a cough.
- The time in which the voice model itself notices an interruption stays as it is.
- #598 (PR #607) renames the microphone button in the same files. Whichever is merged second
  adapts.
- Automated tests can't prove how it sounds with real loudspeakers. That needs one voice
  test by a person.

Acceptance scenarios: User Stories 1 to 3 above are the scenarios for the changed intent.

## Clarifications

### Session 2026-12-30

Answers by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/611#issuecomment-8216362861) to presentation `P603-1`.

- Q1 (FR-002): How quiet should Allegro get when the caller starts to speak? → About a
  fifth of the full volume: clearly quieter, still understandable.
- Q2 (FR-004): When should the volume go back up if Allegro doesn't stop? → When the caller
  has been quiet for 0.6 seconds, after 5 seconds at the latest, even if the sound goes on.
- Q3 (FR-005): What should happen to Allegro's words while the volume is lower? → Allegro
  goes on speaking quietly. Every word is played, a few of them at the lower volume.
- Q4 (FR-006): How should the page keep Allegro's own voice from the loudspeaker from
  lowering the volume? → While Allegro is heard, the caller has to be clearly louder than
  for "Hearing you". The plan sets the exact level.
- Q5 (FR-004): May the volume go down again after the 5 seconds while the same sound goes
  on? → No. The caller has to be quiet for 0.6 seconds first. Otherwise a television would
  make the volume go down and up all the time (agent decision Q5).
- Q6 (FR-003): When does the page take Allegro's silence for the end of its answer? → After
  0.6 seconds, like the status "Speaking". A shorter pause between two sentences changes
  nothing (agent decision Q6).
- Q7 (SC-005): May the existing tests change? → Their expectations may not. The stand-in for
  the browser's sound knows no smooth change of the volume yet and learns it (agent decision Q7).
