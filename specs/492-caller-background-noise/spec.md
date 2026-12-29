# Feature Specification: Console v2 · Simulated callers: background noise

**Feature Branch**: `copilot/feature-console-v2-simulated-callers-background-no`

**Issue**: #492

**Created**: 2026-12-28

**Status**: Draft

**Input**: [Console v2 · Simulated callers: background noise](https://github.com/PerfectThymeTech/allegro/issues/492): mix background noise into the calls of simulated voice callers.

```sdd-scope
{
  "repair": false,
  "expected": "A voice caller whose background has a sound is heard with a matching noise at a set level during its whole call, by Allegro and through Listen in; with Quiet and any other text the sound is unchanged",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Allegro and everyone who listens in hear the noise of a simulated caller"},
    "intentChanged": {"value": "yes", "fact": "FR-003 of specs/363-voice-callers says the background is not used in a call; now it is"},
    "interaction": {"value": "yes", "fact": "Listen in gets different sound, and one line at the Background field names the backgrounds that have a sound"},
    "interface": {"value": "no", "fact": "The sound keeps its format and path, and the background still is not sent to the runtime"},
    "data": {"value": "no", "fact": "The background is already stored with each caller, and the sound of a call is never stored"},
    "access": {"value": "no", "fact": "Who may start a call and listen in stays as in #363"},
    "security": {"value": "no", "fact": "The sounds are fixed files of the app; no new input, connection or permission is added"},
    "privacy": {"value": "no", "fact": "The sounds have no understandable voices, and no sound is stored or logged"},
    "breaking": {"value": "no", "fact": "Saved callers stay valid, and callers with Quiet and text callers behave as before"},
    "destructive": {"value": "no", "fact": "Nothing stored is changed or deleted"},
    "irreversible": {"value": "no", "fact": "Reverting the change makes every call quiet again"}
  }
}
```

Acceptance scenarios: new cases for the noise in a call, its level, its loop, Listen in, "Quiet" and other backgrounds, listed under the user stories below.

Visual decision: one line of help below the Background field, in the existing style of such lines (Q1). Nothing else on the page changes.

Diagram decision: not required

## Clarifications

### Session 2026-12-28

@marvinbuss answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/516#issuecomment-8167675650).

- Q1 (FR-007): What does a call sound like when the background isn't in the list? → No noise for any other text, and one line at the field names the backgrounds that have a sound.
- Q2 (FR-002): How loud is each background? → Train 20 dB below the voice, Street and Busy office 10 dB below. The levels are kept in one place, so that they are easy to change after the first real call.
- Q3 (FR-008): Who decides whether the sounds are good enough? → Measurements are enough for the merge. The sounds are listened to in `int` with **Listen in**. One that doesn't fit becomes a bug and is replaced. Nobody has listened to them yet.
- Same comment (FR-006): Times and turns come from the caller's voice before the noise is mixed in, because #155 and #374 use them.
- Same comment (FR-011): A noisy line must not keep a call alive. It still ends at the caller's limits.
- Same comment (scope): one script makes the three sounds. No new setting, no new dependency, and no change to the files of runs (#513).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Try Allegro on a noisy line (Priority: P1)

An editor tries a caller who calls from a train, a street or an office, and learns how Allegro copes.

**Why this priority**: It is the purpose of this feature. Real customers rarely call from a silent room.

**Independent Test**: Hold a call with a stand-in for the voice model and compare the sound that Allegro receives with the caller's voice.

**Acceptance Scenarios**:

1. **Given** a voice caller with the background "Train, light noise", "Street" or "Busy office", **When** it calls, **Then** Allegro receives its voice mixed with the sound of that background, at the level of its setting.
2. **Given** such a call, **When** the caller is silent, **Then** Allegro still receives the noise.
3. **Given** a call that lasts longer than the sound, **When** the sound starts again, **Then** there is no gap and no click.
4. **Given** a voice caller with "Quiet" or a background that isn't in the list, **When** it calls, **Then** Allegro receives exactly the same sound as before this feature.
5. **Given** an editor who changes a caller, **When** they reach the Background field, **Then** one line there names the backgrounds that have a sound, and a screen reader reads it with the field.

### User Story 2 - Hear the noise while listening in (Priority: P2)

An editor or tester who listens in hears the caller as Allegro does.

**Why this priority**: Otherwise nobody could tell why Allegro misunderstood something.

**Independent Test**: Listen to a call with noise and to one with "Quiet".

**Acceptance Scenarios**:

1. **Given** a running call with noise, **When** someone switches **Listen in** on, **Then** they hear Allegro and the caller with the noise, also while both are silent.
2. **Given** a call with "Quiet", **When** someone listens in, **Then** they hear the same as before this feature.

### Edge Cases

- The Background field accepts any text, and a model can write a caller with another background. Such a call has no noise, also when the words come close, for example "Street, loud".
- Voice and noise together are too loud for the sound format: the loudest moments are limited and never turn into crackling from an overflow.
- Noise isn't speech of the caller. It never starts, extends or splits a part of the transcript, changes the stored times, counts as a turn or an interruption, or keeps a call alive.
- The caller says its last words, which Allegro doesn't hear (#363): Allegro receives only the noise, and a listener hears both.
- The call falls behind for a moment: the noise goes on from where it was.
- Allegro takes noise for speech, or misses words: that is what the feature shows. The app doesn't correct it.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Noise in the call**: For a voice caller whose background is "Train, light noise", "Street" or "Busy office", its matching sound is mixed into the caller's side before it is sent to Allegro. It lasts from the start of the call to its end, also while the caller is silent.
- **FR-002 Level**: Each background has one fixed level, compared with normal speech: "Train, light noise" is 20 dB quieter, "Street" and "Busy office" are 10 dB quieter. The levels are kept in one place.
- **FR-003 Loop**: Each background has one short sound that repeats without a gap or click for as long as the call lasts.
- **FR-004 Quiet**: With "Quiet" and with every background that isn't in the list, the caller's sound is sent and played unchanged.
- **FR-005 Listen in**: Listeners hear the caller with the same noise that Allegro receives. Allegro's own voice gets no noise.
- **FR-006 Measurements stay**: The transcript's parts, the stored times, turns, interruptions, silences and endings are decided from the caller's voice before the noise is mixed in. They are the same with and without noise.
- **FR-007 Other backgrounds**: A background that isn't in the list has no noise. One line at the Background field names the three backgrounds that have a sound.
- **FR-008 Origin of the sounds**: The sounds are generated, and what generates them is in the repository, so they can be made again. No voice in them can be understood. Measurements are enough for the merge. People listen to the sounds afterwards in `int` with **Listen in**. A sound that doesn't fit is a bug and is replaced, if needed by a freely licensed one with its source and license in the repository. No document says that somebody has listened before somebody has.
- **FR-009 No audio in logs**: Logs, traces and audit records hold no audio.
- **FR-010 Documentation**: The maintained documentation says which backgrounds have a sound, how loud they are, where the sounds come from and what happens with other text.
- **FR-011 No endless calls**: Noise alone doesn't count as activity of the caller. A noisy call in which both sides are silent ends as it does today, and every noisy call ends at the latest at the caller's limits of minutes and turns.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In a test, the noise that Allegro receives has the level of its background within 1 dB, while the caller speaks and while it is silent.
- **SC-002**: In a test over at least three repetitions, the step from the end of a sound to its start is no larger than the steps within it.
- **SC-003**: With "Quiet" and with a background that isn't in the list, the sent sound is identical to the caller's voice, byte for byte.
- **SC-004**: The same call with and without noise gives the same parts, times, turns, interruptions and ending when the stand-in for Allegro answers the same.
- **SC-005**: Known test sound appears in no log, trace or audit record.
- **SC-006**: A noisy call in which nobody speaks any more ends as the same call without noise does, and at the latest at the caller's limit of minutes.

## Assumptions

- The rules of #363 apply wherever this specification says nothing else.
- Capital letters and spaces at the edges don't matter when a background is compared with the list.
- A sound starts at the same place in every call, so that two calls of the same caller can be compared.
- Voice callers that are already saved with a background get its noise from their next call on.
- Text callers have no sound, so their background stays unused.
- "Normal speech" is one fixed reference level that the plan sets and documents. The noise doesn't follow how loud the caller speaks at the moment.

### Out of scope

- Own sounds, noise on Allegro's side, noise in datasets (#356), a separate control for the volume, and runs with voice callers (#513).
