# Feature Specification: A caller who asks for a moment gets it, also when the voice stays quiet

**Issue**: [#713](https://github.com/PerfectThymeTech/allegro/issues/713)

**Observed behavior**: In recorded runs of 2 January 2027 in `int`, a simulated caller says
"One moment, I have to look for it." In run 116 the voice answered "Of course. Take your
time.", and the caller had 56 seconds and came back. In runs 115 and 117 the voice said
nothing. "Are you still there?" came after 30 and 31 seconds, and run 117 ended after one
minute.

**Expected behavior**: A caller whose last turn asks for a moment has at least 60 seconds of
quiet before the question, whether the voice answers or not.

**Cause**: The request for a moment is recognized only by Allegro's own answer, such as
"take your time". Since [#698](https://github.com/PerfectThymeTech/allegro/issues/698) and
[#704](https://github.com/PerfectThymeTech/allegro/issues/704), the voice stays quiet when it
has nothing to say, so this answer is often missing.

```sdd-scope
{
  "repair": true,
  "expected": "After the caller's last turn asks for a moment in English or German, the question whether they are still there comes after 60 seconds at the earliest, also when the voice says nothing.",
  "source": {
    "kind": "spec",
    "revision": "commit:14210f5e57e8ff3dfdda9e5674383f73947e0941",
    "reference": "specs/584-ask-before-goodbye/spec.md#FR-004",
    "authority": "The maintainer approved the spec of feature 584 in its gate ledger. FR-004 promises at least 60 seconds to a caller who asked for a moment."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers who ask for a moment are asked later than today, and their silent call lasts longer."},
    "intentChanged": {"value": "yes", "fact": "FR-005 of feature 584 recognizes the request only by Allegro's own words. The caller's words now count too."},
    "interaction": {"value": "no", "fact": "No page, control or text of the console changes. The documented promise of 60 seconds stays."},
    "interface": {"value": "no", "fact": "Messages, codes, settings and log fields stay the same."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The caller's words only choose between two fixed waiting times. They reach no instruction, and the limits for the call and the sign-in stay."},
    "privacy": {"value": "no", "fact": "The transcript of the call is already in memory. The words used here are forgotten at the end of the call and never logged."},
    "breaking": {"value": "no", "fact": "Existing versions and settings work as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-moment-request-response` | **Created**: 2027-01-02 | **Status**: Draft

**Input**: "A caller who asks for a moment gets it only if the voice answers"

**Restores**: FR-004 of [specs/584-ask-before-goodbye](../584-ask-before-goodbye/spec.md)

**Changes**: FR-005 of the same spec: the caller's own words count besides Allegro's. Nothing
in 584 is edited.

Acceptance scenarios: User Story 1 has the quiet voice, User Story 2 the caller who goes on in a new turn.

## Clarifications

### Session 2027-01-02

- Q: Which of the caller's words count when they go on after "One moment"? → A: The caller's
  whole last turn: everything they said since Allegro last spoke. Sentences and pauses don't
  matter, because the punctuation of a transcript is too unreliable. A new turn without a listed
  phrase ends the moment. In doubt, more patience: ending the call of someone who asked for a
  moment is much worse than a question that comes 30 seconds later
  (Q1, [answered by the maintainer](https://github.com/PerfectThymeTech/allegro/pull/714#issuecomment-8296313013)).
- Q: Does it end the moment when the voice hands the words to the agents as a request? → A: No.
  "One moment, could you check my order?" in one turn also gets the 60 seconds after the answer.
  This replaces the sentence of the issue that asks for the normal limit there, and its test
  (Q2, [answered by the maintainer](https://github.com/PerfectThymeTech/allegro/pull/714#issuecomment-8296313013)).
- Q: What if the voice stays quiet between "One moment." and "It's order twelve."? → A: Then
  both belong to one turn, because Allegro didn't speak in between, and the 60 seconds also
  apply to the next silence. This follows the definition in Q1 and its "in doubt, more
  patience" (agent decision Q3).
- Q: What if Allegro begins to speak before the caller has finished? → A: What the caller begins
  to say after that is a new turn, as the definition in Q1 says. The moment then lasts only if
  these words have a listed phrase too, or Allegro's answer has one (agent decision Q6).

Visual decision: none, the feature has no visual output; the existing documentation text and diagram of idle time keep their structure

Diagram decision: not required

## User Scenarios & Testing

### User Story 1 - The moment doesn't depend on the voice (Priority: P1)

As a caller who has to look something up, I want to have the time I asked for, even if
Allegro says nothing to it.

**Why this priority**: This is the failure that was seen.

**Independent Test**: Ask for a moment in a call with an idle limit of 30 seconds, let the
voice stay quiet, and measure when the question comes.

**Acceptance Scenarios**:

1. **Given** the caller said "One moment, I have to look for it." and the voice said nothing,
   **When** the caller is silent, **Then** no question comes in the first 60 seconds.
2. **Given** the same in German, such as "Einen Moment, ich muss nachsehen.", **When** the
   caller is silent, **Then** the same applies.
3. **Given** the caller asked for a moment and the voice answered without a listed phrase,
   such as "Of course.", **When** the caller is silent, **Then** the same applies.
4. **Given** the caller's words contain no listed phrase and Allegro said "Take your time.",
   **When** the caller is silent, **Then** they have at least 60 seconds, as today.
5. **Given** the question came after the 60 seconds, **When** the caller stays silent for
   another idle limit, **Then** the goodbye comes, as today.

### User Story 2 - Only the last turn counts (Priority: P1)

As a caller who asked for a moment and then goes on, I want the call to behave normally again.

**Why this priority**: Otherwise one "One moment" would delay every later question.

**Independent Test**: Say "One moment", let Allegro answer, say something else, then nothing,
and measure when the question comes.

**Acceptance Scenarios**:

1. **Given** the caller said "One moment.", Allegro said "Of course.", and the caller then said
   "It's order twelve.", **When** the caller is silent, also after the answer to it, **Then** the
   question comes at the normal idle limit.
2. **Given** the caller went on in a new turn and then asks for a moment again, **When** they are
   silent, **Then** they have at least 60 seconds again.
3. **Given** the caller said "One moment, could you check my order?" in one turn, **When** the
   request was answered and the caller is silent, **Then** the request was handled like any other,
   and they have at least 60 seconds.
4. **Given** the caller said "One moment.", the voice stayed quiet, and the caller then said
   "It's order twelve.", **When** they are silent, **Then** they have at least 60 seconds.

### Edge Cases

- The caller answers "Are you still there?" with "One moment": they have at least 60 seconds again.
- The idle limit is longer than 60 seconds: the question comes at the idle limit, not earlier.
- The caller's words arrive late, after the voice has already answered: they still count, and the
  order in which the words were spoken decides what belongs to a turn.
- The voice says several things after the request for a moment: the caller's last turn stays the same.
- Allegro begins to answer while the caller is still speaking: what the caller begins to say after
  that is a new turn, as the definition says.
- A phrase is only part of a longer word, such as "Momentaufnahme": it doesn't count.
- The caller asks in another language or in words that aren't listed, and Allegro's answer has
  no listed phrase either: the question comes at the normal idle limit.
- A listed phrase is meant differently, such as "ich suche einen neuen Tarif": the question may
  come later than usual. The call isn't cut off.
- Allegro itself says "One moment, I'm checking": this isn't a request of the caller.

## Requirements

### Functional Requirements

- **FR-001**: If the caller's last turn asks for a moment, the question MUST come no earlier than
  60 seconds, and no earlier than the idle limit, after the last words of the call. This MUST NOT
  depend on whether or what the voice answers, or on whether it hands the words to the agents as a
  request.
- **FR-002**: The caller's last turn asks for a moment when it contains a phrase of one short, fixed
  list in English and German. It MUST contain at least: "one moment", "just a moment", "one
  second", "just a sec", "hold on", "hang on", "give me a minute", "bear with me", "let me
  look", "let me find", "I have to look"; "einen Moment", "Moment bitte", "einen Augenblick",
  "eine Sekunde", "ich schaue nach", "ich muss nachsehen", "ich suche". Only whole words count.
  No model request may be used.
- **FR-003**: The caller's last turn is everything the caller said since Allegro last spoke,
  whatever pauses it has. A new turn without a listed phrase MUST end the moment that the caller's
  words gave: a later silence gets the normal idle limit, unless the caller asks for a moment again
  or FR-004 applies. A request in any turn MUST be handled as usual.
- **FR-004**: Allegro's own words MUST keep counting as today.
- **FR-005**: After the 60 seconds, the question and the end of the call MUST follow as today.
  The limits for the whole call and the sign-in stay.
- **FR-006**: The words used for this MUST stay in memory and for the call only. The log entry of
  the question MUST keep its field for a requested moment, which is now also true for the
  caller's own words, and MUST NOT get content.
- **FR-007**: The documentation of voice calls MUST describe the new rule.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In the automated tests, a caller who asked for a moment in English or German and
  got no answer hears no question in the first 60 seconds of silence, with an idle limit of 30
  seconds. This fails before the change.
- **SC-002**: In the automated tests, the question comes at the normal idle limit after a caller
  asked for a moment, got an answer and went on in a new turn without a listed phrase.
- **SC-003**: The existing tests of the question, the 60 seconds and the goodbyes pass with the same
  expected results.

## Assumptions

- The normal idle limit includes the few seconds by which the question starts earlier today: with
  30 seconds, it comes after about 27.
- The plan shows the complete list of phrases, and the approval confirms it.
- A phrase that is recognized by mistake costs at most a later question. One that isn't
  recognized leads to the question at the normal limit, as today.
- A request in the same turn as "One moment" is followed by the longer wait. The maintainer
  accepted this.

## Out of scope

- Other languages.
- The voice text, and when the voice stays quiet.
- A setting for the phrases or the 60 seconds.
