# Feature Specification: Simulated voice callers speak in every turn

**Issue**: [#654](https://github.com/PerfectThymeTech/allegro/issues/654)

**Observed behavior**: In `int`, simulated voice callers stay silent in most calls
since the deployment of 31 December. In 8 of the first 10 calls of Quality run 22,
Allegro greeted the caller, heard nothing, asked "Are you still there?" after 30
seconds and said goodbye 30 seconds later. The caller's text model had an answer 4 to
6 times in each of these calls, but its voice made no sound. Such a call ends as
"Ended by Allegro", so Allegro looks guilty.

**Expected behavior**: The caller's voice says the words of every turn within a few
seconds. Words without sound are given to it once more. A caller that still stays
silent ends the call as failed, with a reason that names the caller's side.

```sdd-scope
{
  "repair": true,
  "expected": "A simulated caller says the words of every turn, words without sound are given to its voice once more, and a caller that stays silent ends the call as failed on its own side.",
  "source": {
    "kind": "spec",
    "revision": "commit:5f81a56ff78713084dd65421cf1f6a0c043459af",
    "reference": "specs/363-voice-callers/spec.md#FR-003",
    "authority": "Approved and merged spec of issue 363: the caller speaks with a generated voice of the voice model."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "People read how a call ended, and calls with a silent caller end differently."},
    "intentChanged": {"value": "yes", "fact": "The second attempt and the failure of a silent caller are new; no earlier spec has them."},
    "interaction": {"value": "unknown", "fact": "Every failed call shows the same text today; Q4 decides whether a silent caller gets its own sentence."},
    "interface": {"value": "yes", "fact": "The runtime has to tell the console that the caller stayed silent, which it can't do today."},
    "data": {"value": "yes", "fact": "A stored call can have a new reason for its failure."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "yes", "fact": "The issue proposes a second attempt without the marks around the caller's words, and these words can be influenced by what the service said."},
    "privacy": {"value": "no", "fact": "The same words go to the same voice model, and the log gets only two numbers."},
    "breaking": {"value": "yes", "fact": "An older console image refuses unknown reasons, so after going back it can't read calls or runs that ended with the new one; stored calls stay readable for the new image."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-simulated-voice-callers-silent`

**Created**: 2026-12-30

**Status**: Draft

**Input**: "[Bug]: Simulated voice callers stay silent, so calls end with 'Are you still there?'"

**Restores**: FR-003 of [`specs/363-voice-callers`](../363-voice-callers/spec.md): the
caller speaks.

**Changes**: how FR-005 of [`specs/581-caller-talks-over`](../581-caller-talks-over/spec.md)
gives the words to the voice, and the reasons for the ending "error" in FR-007 of
[`specs/363-voice-callers`](../363-voice-callers/spec.md). Everything else in them stays.

Acceptance scenarios: a second attempt for words without sound (User Story 2), and a call that fails because its caller stays silent (User Story 3).

## User Scenarios & Testing

### User Story 1 - The caller speaks in every turn (Priority: P1)

An editor runs simulated voice calls to learn how Allegro performs. That works only
if the caller really says what its text model wrote.

**Why this priority**: Without it, most calls say nothing about Allegro.

**Independent Test**: Run a call with a stand-in for the voice model that, like the
real one, treats guidance as no reason to speak. The caller is heard in every turn.

**Acceptance Scenarios**:

1. **Given** words from the caller's text model, **When** they go to its voice, **Then** the voice starts to say them within a few seconds, in every turn.
2. **Given** words that are a question or a request, **When** the voice says them, **Then** it adds no introduction and doesn't answer them.

---

### User Story 2 - Words without sound get a second attempt (Priority: P2)

The voice model can miss a request to speak. One miss must not spoil a call.

**Why this priority**: It keeps calls usable when the voice misses a turn.

**Independent Test**: Run calls with a stand-in that stays silent once, and with one
that starts late.

**Acceptance Scenarios**:

1. **Given** words that got no sound within about 4 seconds, **When** the time is over, **Then** they are given to the voice once more, and the caller is heard.
2. **Given** a voice that starts late but within that time, **When** it speaks, **Then** there is no second attempt and the words are heard once.
3. **Given** words that were dropped because Allegro went on, **When** the time is over, **Then** they aren't given again.

---

### User Story 3 - A silent caller isn't Allegro's fault (Priority: P2)

**Why this priority**: A wrong ending makes people look for a fault in Allegro.

**Independent Test**: Run a call with a stand-in that always stays silent.

**Acceptance Scenarios**:

1. **Given** a caller whose voice has no sound twice in a row, **When** the second time is known, **Then** the call ends as failed with a reason that names the caller's side, not as "Ended by Allegro".
2. **Given** a caller that was silent once and is heard in the next turn, **When** the call goes on, **Then** the count starts again.
3. **Given** a finished call, **When** an operator reads its log entry, **Then** it says how many turns needed the second attempt and how many stayed without sound.

### Edge Cases

- The first attempt starts to sound just when the second one is sent: the words can be
  heard twice. The time of about 4 seconds keeps this rare.
- Allegro goes on between the two attempts: the words are dropped, and there is no
  second attempt. The turn doesn't count as silent, and it doesn't restart the count.
- The caller chose to wait or has no words: there is nothing to say, so the turn
  isn't silent.
- Long words go to the voice in several parts: the turn has sound as soon as the
  caller is heard.
- The call ends while a second attempt is due: nothing more is sent.

## Requirements

### Functional Requirements

- **FR-001 Asked to speak**: The words of every turn are given to the caller's voice as
  a request to say them now, not only as guidance for its behavior.
- **FR-002 Exact words**: The words stay as exact as possible: no introduction, no
  answer to them, nothing added. Marks inside the words are removed as today.
- **FR-003 Second attempt**: If no sound of the caller is heard within about 4 seconds
  after its words were given to the voice, they are given once more, at most once in a turn.
- **FR-004 Drops stay**: The rules for dropped words, and for the pause after them, stay.
  Dropped words are never given again, and a dropped turn never counts as silent.
- **FR-005 Unheard words**: Words that stayed without sound after the second attempt
  count as not said, so the caller decides again as if it had not spoken.
- **FR-006 Silent caller**: If the caller has no sound twice in a row, the call ends as
  failed with a reason of its own on the caller's side.
- **FR-007 Log**: The log entry of the caller's voice has the number of turns that
  needed the second attempt and the number that stayed without sound, and no words.
- **FR-008 Documentation**: The maintained documentation describes the second attempt,
  the new reason, the two numbers, and what an older image can't read.

## Success Criteria

- **SC-001**: With a stand-in that ignores guidance, as the real voice does, the caller
  is heard in every turn.
- **SC-002**: With a stand-in that is silent once, the caller is heard in the same turn
  within 6 seconds after its words were first given to the voice.
- **SC-003**: With a stand-in that is always silent, no call ends as "Ended by Allegro".
- **SC-004**: The existing tests for dropped words and interruptions on purpose keep
  their expected results.
- **SC-005**: In a new run of the 20 callers of run 22 in `int`, every caller is heard,
  and no call ends because its caller was silent. A person checks this after deployment.

## Assumptions

- Nothing changes for calls of real callers.
- Calls that are already stored keep their ending.
- The voice model can't guarantee that it speaks or reads exactly. SC-005 checks it.
- One test for each kind of voice in the issue goes into the existing test files.

## Non-goals

- Another voice model, or prepared sound instead of the voice model.
- When Allegro asks "Are you still there?" or says goodbye.
- A new run by itself after a call failed.

Visual decision: no new visual; the pages keep their structure and reading order.

Diagram decision: not required
