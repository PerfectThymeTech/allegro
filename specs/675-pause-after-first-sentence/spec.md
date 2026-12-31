# Feature Specification: No long pause after the first sentence of an answer

**Issue**: [#675](https://github.com/PerfectThymeTech/allegro/issues/675)

**Changes**: what follows the first sentence, which FR-005 of
[feature 587](../587-answer-sooner-voice/spec.md) describes without a limit for the pause

**Observed behavior**: Allegro says the first sentence of an answer early and then sometimes stops
for up to 1.8 seconds before the rest. A caller can take that for the end and start to speak.

**Expected behavior**: The rest follows the first sentence after at most about half a second. An
early answer still starts as soon as now, and an interruption still stops the rest.

```sdd-scope
{
  "repair": true,
  "expected": "In 90 percent of the early answers with a pause, the rest follows the first sentence after at most 0.6 seconds, and the time to the answer is not longer than in quality run 23.",
  "source": {
    "kind": "spec",
    "revision": "commit:7b21a5887914c6e9bc26ded04ccadb29c2196e3f",
    "reference": "specs/587-answer-sooner-voice/spec.md#FR-005",
    "authority": "Approved and merged spec of issue 587: the rest is given to the voice in one piece when the answer is complete. Its third clarification foresees a follow-up if the log shows a gap after the first sentence."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear a shorter pause inside an answer."},
    "intentChanged": {"value": "yes", "fact": "Feature 587 sets no limit for the pause; issue 675 asks for at most about half a second. The rest may also have to follow in more than one piece."},
    "interaction": {"value": "no", "fact": "No page, control or displayed text changes."},
    "interface": {"value": "yes", "fact": "The log entry of a voice request gets times that show what the rest waited for."},
    "data": {"value": "no", "fact": "No stored conversation or record changes its form."},
    "access": {"value": "no", "fact": "No permission or role changes."},
    "security": {"value": "no", "fact": "No check, boundary or secret is touched."},
    "privacy": {"value": "no", "fact": "The new log values are times in seconds, without words of the call."},
    "breaking": {"value": "no", "fact": "Existing log values keep their names and meanings; the new ones are added."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the present behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-allegro-pause-issue`
**Created**: 2026-12-31
**Status**: Draft
**Input**: "Allegro pauses for up to 1.8 seconds after the first sentence of an answer"
Acceptance scenarios: a late or missing confirmation of the first sentence, a rest that is ready early, a rest that is written slowly, and an interruption in each case

## What was observed

In quality run 23 in `int` (31 December), 21 of 22 early answers had a pause: half of them up to
0.5 seconds, 90 % up to 1.2 and the longest 1.8. Nine of the 21 lasted 0.8 seconds or longer.

### What the rest waits for today

The runtime gives the rest to the voice model (GPT-Live) after **all** of these:

1. The agent has written the whole answer.
2. GPT-Live has said the first word of the first sentence.
3. GPT-Live has confirmed that it received the first sentence, or 2 seconds have passed since its
   first word was noticed. The confirmation doesn't mean that the sentence was spoken.

It doesn't wait for the end of the first sentence's sound.

A trial with a scripted voice shows the effect of steps 2 and 3. The whole answer was already
written, and the times count from then:

| First word after | Confirmation after | Rest given after |
| --- | --- | --- |
| 0.0 s | 0.0 s | 0.06 s |
| 0.0 s | 1.0 s | 1.00 s |
| 0.8 s | 0.5 s | 0.82 s |
| 0.0 s | never | 2.06 s |
| 0.8 s | never | 2.82 s |

### What isn't known yet

- **How late the confirmation comes in a real call.** The log doesn't hold it.
- **How long GPT-Live needs to go on speaking** when it gets the rest while it still says the first
  sentence, or after it. The scripted voice can't show that.
- **Whether a text that arrives during the first sentence can cut it off.** An instruction did so
  in all 10 trials of
  [feature 007](../007-shared-conversation-history/research.md#r15-probes-on-int-before-implementation).
  The rest is another kind of message, and no such trial with it was found.

The example in the issue (heard after 1.97 seconds, all written after 2.24, pause of 1.0) fits both
a late confirmation and a slow new start of GPT-Live. So the cause is narrowed down, not proven.

## User Scenarios & Testing

### User Story 1 - An answer without a gap (Priority: P1)

As a caller, I want an answer to go on after its first sentence, so that I don't think it is over
and start to speak.

**Independent Test**: Give a finished answer to a scripted voice that confirms late or never, and
measure when it gets the rest. Then compare the pauses of a new recorded run with run 23.

**Acceptance Scenarios**:

1. **Given** the whole answer is written while the voice says the first sentence, **When** the
   confirmation comes late or never, **Then** the voice gets the rest in time to go on without a
   long pause.
2. **Given** the agent still writes, **When** the first sentence ends, **Then** no long pause comes
   in the middle of the answer.
3. **Given** any early answer, **When** nobody interrupts it, **Then** every sentence comes once, in
   order and to its end.

### User Story 2 - As fast and as easy to stop as now (Priority: P1)

As a caller, I want the answer to start as soon as now and to stop when I speak.

**Independent Test**: Repeat the existing tests of early answers and interruptions, and compare the
time to the answer with run 23.

**Acceptance Scenarios**:

1. **Given** an early answer, **When** its first sentence is ready, **Then** it starts as soon as
   today.
2. **Given** the rest hasn't been given to the voice, **When** the caller interrupts, **Then** the
   rest is dropped, as today.
3. **Given** the caller only says "okay", **When** the rest is due, **Then** it still follows.

### User Story 3 - The cause is visible (Priority: P2)

As a maintainer, I want the log to say what the rest waited for, so that I can explain a pause
without guessing.

**Independent Test**: Delay each step with the scripted voice and read the log entry.

**Acceptance Scenarios**:

1. **Given** an early answer, **When** its request is logged, **Then** the entry shows when the
   first sentence was confirmed and when the voice got the rest.

### Edge Cases

- The confirmation never comes: the rest must not wait 2 seconds for it.
- Nobody hears the first sentence: unchanged, it is sent once more, and the rest never comes alone.
- The agent uses a tool or hands over after the first sentence: unchanged (feature 587).
- An answer longer than one message to the voice: its pieces still arrive in order.
- An answer without an early first sentence: unchanged.

## Requirements

### Functional Requirements

- **FR-001**: Once the rest is written, the voice MUST get it early enough that the caller hears at
  most about half a second of silence after the first sentence.
- **FR-002**: A late or missing confirmation of the first sentence MUST NOT delay the rest by itself.
- **FR-003**: If the rest isn't ready in time, no long pause may come in the middle of the answer.
  [NEEDS CLARIFICATION: may the first part start later for this, or do further finished sentences
  follow sooner?]
- **FR-004**: An early answer MUST start as soon as today, within the limits that FR-003 settles.
- **FR-005**: The parts MUST be spoken in order, once and to their end, unless the answer is
  interrupted. Giving the voice the rest MUST NOT cut off the first sentence.
- **FR-006**: An interruption, a newer request, a failure and the end of a call MUST be handled as
  today, also right before the rest is given.
- **FR-007**: The cause MUST be named, with a test that fails before the change and passes after it.
  [NEEDS CLARIFICATION: how is GPT-Live's own share measured?]
- **FR-008**: The log entry of a voice request MUST show when the first sentence was confirmed and
  when the voice got the rest. It MUST NOT hold words of the call.

### Not part of this change

- The time until an answer starts (#587), and pauses inside a sentence or between later sentences
- Texts, voices and settings

## Success Criteria

- **SC-001**: In an automated test with a finished answer and a late or missing confirmation, the
  voice gets the rest without waiting for it. This fails before the change.
- **SC-002**: In a new recorded run, 90 % of the measured pauses last at most 0.6 seconds.
  [NEEDS CLARIFICATION: the run needs the merged change; what happens if it misses this?]
- **SC-003**: In that run, half of the answers are heard within 3.8 seconds with a handover and
  3.4 seconds without.
- **SC-004**: The existing tests of early answers, interruptions and lost answers pass.

## Assumptions

- **Pauses are counted as in the issue**: only answers with a measured pause (0.2 seconds or
  longer) count for the 90 %.
- **The new run uses the same cases as run 23**, so that the two can be compared.

Visual decision: nothing visual is added
Diagram decision: not required
