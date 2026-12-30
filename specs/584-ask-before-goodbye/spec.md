# Feature Specification: Allegro asks whether the caller is still there before it hangs up

**Issue**: [#584](https://github.com/PerfectThymeTech/allegro/issues/584)

**Observed behavior**: A simulated caller in `int` says "One moment, I have to look for
it." Allegro answers "No problem. Take your time." and says goodbye 34 seconds later. A
second call ended the same way after the caller hadn't said anything for a while.

**Expected behavior**: At the idle limit, Allegro first asks shortly whether the caller is
still there and goes on listening. The goodbye comes only after another idle limit
without a word. A caller who asked for a moment has at least 60 seconds before the
question.

**Cause**: At the idle limit (30 seconds in `int`) the call goes straight to the goodbye.
Nothing asks first, and nothing knows that the caller asked for a moment.

```sdd-scope
{
  "repair": false,
  "expected": "At the idle limit of a voice call, the voice asks once whether the caller is still there, in the language of the conversation, and goes on listening. The goodbye comes only after another idle limit without a word. After the caller asked for a moment, the question comes after 60 seconds at the earliest.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear a new question, and a silent call lasts longer."},
    "intentChanged": {"value": "yes", "fact": "FR-020 of feature 008 requires the goodbye when the idle limit is reached. It now comes one idle limit later, after a question."},
    "interaction": {"value": "yes", "fact": "The help text of the idle timeout on Channels and Settings changes, because it would be wrong for voice calls. No control or layout changes."},
    "interface": {"value": "no", "fact": "Messages, codes and settings of the voice connection stay the same. A fixed text for the voice model and one log event are added."},
    "data": {"value": "no", "fact": "No stored field or format changes. The question is part of the transcript like every other spoken sentence."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The question is a fixed text without words of the caller or a model. The limits for the call and the sign-in stay."},
    "privacy": {"value": "no", "fact": "No further words are kept or sent, and the log event holds none."},
    "breaking": {"value": "no", "fact": "Existing versions and settings work as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-call-hang-up-issue` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "A call hangs up on a caller who asked for a moment"

**Changes**: FR-020 of
[specs/008-allegro-platform-hardening](../008-allegro-platform-hardening/spec.md), only
for inactivity: the goodbye starts at the second idle limit in a row, not at the first.
The up to 15 seconds for the goodbye itself stay. Nothing in 008 is edited.

Acceptance scenarios: User Story 1 has the question, the answer and the goodbye, User Story 2 the caller who asked for a moment.

## Clarifications

### Session 2026-12-30

- Q: How should Allegro notice that the caller asked for a moment? → A: By fixed phrases in
  Allegro's own answer, in English and German, as one short list of short word groups. A
  phrase that isn't recognized does no harm, because the question then comes at the normal
  limit (Q1, [answered by the maintainer](https://github.com/PerfectThymeTech/allegro/pull/593#issuecomment-8206859948)).
- Q: Should the help text of the idle timeout in the console say what a voice call now does?
  → A: Yes. "A conversation ends after this long" would be wrong for voice calls, so the
  sentence is corrected in both places (agent decision Q2).
- Q: Does a text conversation end at the idle limit? → A: No, so the help text speaks only of
  voice calls (FR-010, [decided by the maintainer](https://github.com/PerfectThymeTech/allegro/pull/593#issuecomment-8211577162)).

Visual decision: the same help text in the same place on Channels and Settings, read in this order: the allowed range, that the setting is for voice calls, what a voice call does

Diagram decision: not required

## User Scenarios & Testing

### User Story 1 - Allegro asks before it hangs up (Priority: P1)

As a caller who is silent for a while, I want to be asked before the call ends, so that I
can go on.

**Why this priority**: It prevents the hang-up in both calls of the issue.

**Independent Test**: Stay silent in a voice call until the idle limit, and check what is
said and when the call ends, with and without an answer.

**Acceptance Scenarios**:

1. **Given** the caller says nothing, **When** the idle limit is reached, **Then** the
   voice asks in one short sentence whether they are still there, in the language of the
   conversation, and the call goes on listening.
2. **Given** the question was asked, **When** the caller answers, **Then** the call goes
   on as if nothing had happened, and a later silence gets a question again.
3. **Given** the question was asked, **When** the caller stays silent for another idle
   limit, **Then** the goodbye comes as today, and the call ends for inactivity.

### User Story 2 - A caller who asked for a moment gets time (Priority: P2)

As a caller who has to look something up, I want Allegro to wait after it told me to take
my time.

**Why this priority**: The question alone already keeps the call open. This avoids asking
too early.

**Independent Test**: Ask for a moment, let Allegro agree, stay silent and measure when
the question comes.

**Acceptance Scenarios**:

1. **Given** the caller asked for a moment, Allegro answered "No problem. Take your time."
   and the idle limit is 30 seconds, **When** the caller is silent, **Then** the question comes after 60 seconds at the earliest.
2. **Given** the caller asked for a moment and the idle limit is 120 seconds, **When** the
   caller is silent, **Then** the question comes at the idle limit, not earlier.
3. **Given** the caller asked for a moment and then spoke again about something else,
   **When** they are silent later, **Then** the normal idle limit applies.
4. **Given** the question came after a requested moment, **When** the caller stays silent
   for another idle limit, **Then** the goodbye comes.

### Edge Cases

- The caller never said a word after the greeting: the question comes too.
- Allegro agrees in words that aren't on the list, or in another language: the question
  comes at the normal idle limit, and the call isn't cut off.
- The caller speaks while the question is spoken: this counts as an answer.
- The caller answers "One moment" again: they get at least 60 seconds again.
- Allegro itself asks the caller to wait ("One moment, I'm checking"): this isn't a
  request of the caller, so the normal idle limit applies after the answer.
- The question can't be spoken: the call still ends after another idle limit, with the
  goodbye.
- The limit of the whole call or of the sign-in comes first: its goodbye comes as today,
  also between the question and the second idle limit.
- Allegro is still working on a request or speaking: no idle time runs, as today.

## Requirements

### Functional Requirements

- **FR-001**: When the idle limit of a voice call is reached, the voice MUST ask once, in
  one short sentence and in the language of the conversation, whether the caller is still
  there. The call MUST go on listening, and a request of the caller MUST be handled as
  usual.
- **FR-002**: If the caller speaks after the question, the call MUST go on as before it.
  A later silence MUST get a question of its own.
- **FR-003**: If the caller stays silent for another idle limit after the question, the
  goodbye MUST come as today, with the same reason for the end. The second idle limit
  counts from the end of the question.
- **FR-004**: If the caller asked for a moment, the question MUST come no earlier than 60
  seconds, and no earlier than the idle limit, after the last words of the call. This
  ends when the caller speaks again.
- **FR-005**: The caller counts as having asked for a moment when Allegro's own words since
  the caller last spoke contain a phrase from one short, fixed list in English and German.
  The list MUST hold short word groups such as "take your time", "no rush" or "when you've
  got it", not whole sentences. No extra model call may be used for it. Without a listed
  phrase, or in another language, the question comes at the normal idle limit.
- **FR-006**: The limits for the whole call and for the sign-in MUST stay as they are, and
  their goodbyes MUST take precedence over the question.
- **FR-007**: The question MUST be a fixed instruction to the voice model that contains
  no words of the caller or of a model.
- **FR-008**: A log event MUST say that the question was asked and whether the caller had
  asked for a moment. It MUST NOT contain words of the call.
- **FR-009**: Text conversations MUST stay unchanged.
- **FR-010**: The help text of the idle timeout on Channels and Settings MUST speak only
  of voice calls: after this time without a word, Allegro asks whether the caller is still
  there, and it ends the call after the same time again. It MUST NOT say that a text
  conversation ends after this time, because it doesn't.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In the automated tests, no call ends for inactivity without the question
  before it. This fails before the change.
- **SC-002**: In the automated tests, a caller who asked for a moment hears no question
  in the first 60 seconds of silence with an idle limit of 30 seconds.
- **SC-003**: The existing tests for the goodbyes at the limit of the call and of the
  sign-in pass unchanged.
- **SC-004**: Both pages show the same corrected help text, in a test.

## Assumptions

- "At the idle limit" allows the few seconds by which the goodbye starts earlier today.
  With a limit of 30 seconds, it starts after about 27 seconds. The 60 seconds are a
  minimum without this allowance.
- Only words that are recognized count as an answer, as today. Noise doesn't. How the
  caller's words are recognized and renew the idle limit is changed by
  [#580](https://github.com/PerfectThymeTech/allegro/issues/580) and stays untouched here.
- The question is heard and transcribed like every other sentence of Allegro, so a tester
  sees it in the transcript.
- A silent call takes up its place longer: with a limit of 30 seconds about 60 seconds
  instead of 30, and about 90 after a requested moment. The issue asks for this, and the
  number of parallel calls stays the same.
- A simulated caller hears the question like a person and can answer it. The simulation
  needs no change.
- The documentation of voice calls and of the log events is updated in the same change.

## Out of scope

- A setting for the question, its words or the 60 seconds.
- A different idle limit, or a different end reason for silent calls.
- Recognizing a request for a moment with another model.
