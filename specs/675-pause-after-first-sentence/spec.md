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
  "expected": "In an automated call with a finished answer and a late or missing confirmation of the first sentence, the voice gets the rest within one second of its first word, once and in order.",
  "source": {
    "kind": "spec",
    "revision": "commit:7b21a5887914c6e9bc26ded04ccadb29c2196e3f",
    "reference": "specs/587-answer-sooner-voice/spec.md#FR-005",
    "authority": "Approved and merged spec of issue 587: the rest is given to the voice in one piece when the answer is complete. Its third clarification foresees a follow-up if the log shows a gap after the first sentence."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear a shorter pause inside an answer."},
    "intentChanged": {"value": "yes", "fact": "Feature 587 sets no limit for the pause; issue 675 asks for at most about half a second."},
    "interaction": {"value": "no", "fact": "No page, control or displayed text changes."},
    "interface": {"value": "yes", "fact": "The log entry of a voice request gets one new value, how long the finished rest waited, and its pause must stay the silence before the rest."},
    "data": {"value": "no", "fact": "No stored conversation or record changes its form."},
    "access": {"value": "no", "fact": "No permission or role changes."},
    "security": {"value": "no", "fact": "No check, boundary or secret is touched."},
    "privacy": {"value": "no", "fact": "The new log value is a time in seconds, without words of the call."},
    "breaking": {"value": "no", "fact": "Existing log values keep their names and meanings; one is added."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the present behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-allegro-pause-issue`
**Created**: 2026-12-31
**Status**: Draft
**Input**: "Allegro pauses for up to 1.8 seconds after the first sentence of an answer"
Acceptance scenarios: a late or missing confirmation of the first sentence, a rest that is ready early, a rest that is written slowly (unchanged), and an interruption in each case

## Clarifications

### Session 2026-12-31

All three answers are from @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/678#issuecomment-8255425447).

- Q: May an early answer start later if that avoids a pause in the middle? → A: No, and the rest
  still comes in one piece. In run 23 the agents needed about 1.2 seconds for a whole answer, less
  than the first sentence takes to say. Gaps because an agent writes slowly get their own issue.
  (Q1: FR-003, FR-004)
- Q: How do we measure GPT-Live's own share of the pause before the fix is planned? → A: Not before
  it. The fix is planned from what is known, with one simple safeguard: giving the rest earlier
  must not cut off the first sentence or change the order. The log says how long the finished
  rest waited, so that the next run tells our share from that of GPT-Live. (Q2: FR-005, FR-007,
  FR-008)
- Q: What happens if the recorded run after the merge misses the 0.6 seconds? → A: The fix stays,
  and a missed target becomes a new bug issue with its figures. @marvinbuss starts the run after
  the next deployment. (Q3: SC-002, SC-003)
- Q: Which silence counts as the pause once the rest is given during the first sentence? → A: The
  longest one until the voice begins the rest. Today the log takes the first silence after the rest
  was given. With this change that could be a breath inside the first sentence, and it would hide a
  long gap after it. (agent decision Q4: FR-009, SC-002)
- Q: Can the new way of counting make a pause look shorter than in run 23? → A: Yes, if the log
  recognizes the rest too early. The assumption that it can't was wrong and is corrected; what is
  built and measured stays the same. (agent decision Q7)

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
a late confirmation and a slow new start of GPT-Live. So one cause is known, the wait for the
confirmation. How much of the real pauses it explains will show in the next recorded run (Q2).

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
2. **Given** the agent still writes when the first sentence ends, **When** the rest is finished,
   **Then** the voice gets it at once and in one piece.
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

As a maintainer, I want the log to say how long a finished rest waited, so that I can tell our share
of a pause from that of GPT-Live.

**Independent Test**: Delay the first word with the scripted voice and read the log entry.

**Acceptance Scenarios**:

1. **Given** an early answer whose rest was given, **When** its request is logged, **Then** the entry
   shows how long the finished rest waited until the voice got it.
2. **Given** a rest that was never given, **When** the request is logged, **Then** the value is
   missing.
3. **Given** the voice got the rest during the first sentence, **When** it takes a breath in that
   sentence and stops for longer after it, **Then** the logged pause is the longer silence.

### Edge Cases

- The confirmation never comes: the rest must not wait 2 seconds for it.
- The rest is finished before the voice begins the first sentence: it still waits for the first
  word, so that the order holds.
- The caller interrupts after the voice got the rest, but still during the first sentence: the voice
  stops, and a rest that nobody heard is recorded as not delivered, as today after a quick
  confirmation.
- Nobody hears the first sentence: unchanged, it is sent once more, and the rest never comes alone.
- The agent uses a tool or hands over after the first sentence: unchanged (feature 587).
- The voice takes a breath inside the first sentence and stops for longer after it: the log shows the
  longer silence.
- An answer longer than one message to the voice: its pieces still arrive in order.
- An answer without an early first sentence: unchanged.

## Requirements

### Functional Requirements

- **FR-001**: The voice MUST get the rest as soon as the rest is written and the voice has begun to
  say the first sentence, so that at most about half a second of silence follows that sentence.
- **FR-002**: A late or missing confirmation of the first sentence MUST NOT delay the rest by itself.
- **FR-003**: The rest MUST still come in one piece when the agent has finished. If the agent writes
  so slowly that the first sentence ends before, the pause can stay; this change doesn't fix it (Q1).
- **FR-004**: An early answer MUST start as soon as today. The first part MUST NOT be held back or
  made longer (Q1).
- **FR-005**: The parts MUST be spoken in order, once and to their end, unless the answer is
  interrupted. Giving the rest earlier MUST NOT cut off the first sentence or change the order. As
  the safeguard, the voice MUST NOT get the rest before its first word of the first sentence (Q2).
- **FR-006**: An interruption, a newer request, a failure and the end of a call MUST be handled as
  today, also right before the rest is given.
- **FR-007**: The cause on our side MUST be named, with a test that fails before the change and
  passes after it. GPT-Live's own share is measured in the next recorded run, not before (Q2).
- **FR-008**: The log entry of a voice request MUST show how long the finished rest waited until the
  voice got it. It MUST NOT hold words of the call (Q2).
- **FR-009**: The logged pause MUST stay the silence before the rest of the answer, also when the
  voice got the rest during the first sentence. A shorter silence inside the first sentence MUST NOT
  replace it (Q4).

### Not part of this change

- The time until an answer starts (#587), and pauses inside a sentence or between later sentences
- Gaps because an agent writes slowly: they get their own issue if the next run shows them (Q1)
- A trial with the real GPT-Live before the change (Q2)
- Texts, voices and settings

## Success Criteria

- **SC-001**: In an automated test with a finished answer and a late or missing confirmation, the
  voice gets the rest without waiting for it. This fails before the change.
- **SC-002**: In a new recorded run, 90 % of the measured pauses last at most 0.6 seconds.
  The run follows the merge and the next deployment. If it misses this, the fix stays and a new
  bug issue gets the figures (Q3).
- **SC-003**: In that run, half of the answers are heard within 3.8 seconds with a handover and
  3.4 seconds without. The same rule applies if it misses this (Q3).
- **SC-004**: The existing tests of early answers, interruptions and lost answers pass. Only tests
  that hold the rest back through the confirmation, or that end a request at its first pause, are
  adapted, and each keeps what it proves.
- **SC-005**: In an automated test with a short silence inside the first sentence and a long one
  after it, the log shows the long one, whether the rest was given early or late.

## Assumptions

- **Pauses are counted as in the issue**: only answers with a measured pause (0.2 seconds or
  longer) count for the 90 %. The log now takes the longest silence before the rest instead of the
  first one, which by itself makes no pause look shorter than in run 23. But it recognizes the rest
  only by its words. If it does so too early, a pause is logged too short or not at all. The run
  therefore compares the log with at least three recorded calls (Q7).
- **The new run uses the same cases as run 23**, so that the two can be compared.
- **GPT-Live finishes the first sentence when it gets the rest meanwhile.** This happens today
  whenever the confirmation comes quickly. No trial has measured it, and the run will show it.

Visual decision: nothing visual is added
Diagram decision: not required
