# Feature Specification: The voice keeps the caller's language, promises nothing early and reads numbers clearly

**Issue**: [#583](https://github.com/PerfectThymeTech/allegro/issues/583)

**Observed behavior**: In 20 simulated calls in `int` the voice sounded friendly and
clear, but what it said and when often wasn't what a person would do:

- An English caller corrected an order number ("15 … no, sorry, I mean fifty") and got
  the answer in French.
- The voice said "I'll connect you with the right person" and then "Sorry, I can't
  transfer you".
- Nearly every answer began with "I'll check that" or similar, 14 times in one call.
- Order numbers were read as one number or wrong: "invoice two thousand and two",
  "acht-eins-fünfzehn" for 815.
- Nothing showed the caller that somebody was listening.

**Expected behavior**: The voice stays in the caller's language, acknowledges briefly
and only when it helps, promises no result, makes short listening sounds, waits after a
question, stops at once when interrupted, reads numbers digit by digit in small groups,
and answers in one or two sentences.

**Cause**, confirmed in the code: the default texts ask for it or leave it open.

- The language rule changes the language "as soon as the user speaks or writes in
  another language", without saying what counts.
- The voice is told to stay quiet while the caller talks.
- No text says how to read numbers, how to acknowledge, or not to announce a result.

```sdd-scope
{
  "repair": true,
  "expected": "With the default texts, the voice stays in the caller's language, acknowledges briefly without a promise, makes short listening sounds, waits after a question, stops at once when interrupted, reads order, invoice and phone numbers digit by digit in small groups, and answers in one or two sentences.",
  "source": {
    "kind": "contract",
    "revision": "commit:6e9c1771d842b0a99df8e1d9be18dd99bc6af919",
    "reference": "specs/006-modality-aware-agents/research.md#r2-what-the-speaking-model-is-told",
    "authority": "The implemented design of feature 006 defines the default text for the speaking voice and its listening, interruption and handover rules. FR-006 of the same feature lets a conversation change its language only once the user speaks or writes in another language, which the English caller in the issue never did."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear other words, listening sounds and pauses."},
    "intentChanged": {"value": "yes", "fact": "Listening sounds were forbidden by the default text, one word was enough to change the language, and answers had up to three sentences. The issue replaces all three."},
    "interaction": {"value": "no", "fact": "No control, page or layout changes. The console shows the new default texts in the existing text boxes."},
    "interface": {"value": "no", "fact": "Fields, limits, messages and settings stay the same."},
    "data": {"value": "no", "fact": "No stored field or format changes, and stored texts are not rewritten."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The texts give no new permission. Checks and tools stay the same, and work is still handed over with the same command."},
    "privacy": {"value": "no", "fact": "The texts are fixed and contain no words of a call. Nothing more is kept or logged."},
    "breaking": {"value": "no", "fact": "Existing versions and settings keep working."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous texts."}
  }
}
```

**Feature Branch**: `copilot/fix-voice-language-issues` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "The voice switches the language, promises too early and reads numbers wrong"

**Restores**: FR-006 of
[specs/006-modality-aware-agents](../006-modality-aware-agents/spec.md).

**Changes**: when a conversation changes its language (FR-006 of 006), and the content
of the default voice texts (FR-009 and FR-014 of 006). Their structure stays.

Acceptance scenarios: User Story 1 covers language and numbers, User Story 2 what is said before and in an answer, and User Story 3 listening, waiting and interruptions.

Diagram decision: not required

Visual decision: No mockup. Only the wording in existing text boxes of the console changes.

## Clarifications

### Session 2026-12-30

@marvinbuss answered round 1 (P583C1) in [this comment](https://github.com/PerfectThymeTech/allegro/pull/592#issuecomment-8207073807).

- Q1: When may the voice leave English at the start of a call? → A: A short phrase of two
  or more clear words in another language is enough for the first change. After that, only a
  whole sentence changes the language.
- Q2: Does the new language rule also apply to text conversations? → A: Yes. Nothing else in
  the text rules changes.
- Q3: When may the voice acknowledge? → A: Only when something must be looked up or done,
  and not in two answers in a row. A question that the voice can answer itself, such as
  "what did you say?", never gets an acknowledgement.
- Q4: Which result must the check in `int` reach? → A: The one in SC-003, compared with the
  20 calls of runs 20 and 21. The maintainer repeats them after the deployment and records
  the result.
- Scope → A: Only the texts named in the issue change, so that the change fits together with
  issue #582 (progress rules) and issue #586 (words for handing over work).

## User Scenarios & Testing

### User Story 1 - The caller is understood and understands (Priority: P1)

As a caller, I want answers in my language and numbers that I can write down.

**Why this priority**: An answer in another language or a wrong number makes a call
useless.

**Independent Test**: Correct a number in the middle of a sentence, name a foreign
company, and ask for an order number and an amount. Listen to the language and the digits.

**Acceptance Scenarios**:

1. **Given** a conversation in English, **When** the caller says a name, a number or a
   single foreign word, or speaks with an accent, **Then** the voice stays in English.
2. **Given** a conversation in English, **When** the caller says a whole sentence in
   German, **Then** the conversation goes on in German.
3. **Given** an answer with order number 815, **When** the voice says it, **Then** the
   caller hears "eight, one, five", in their language.
4. **Given** an answer with a longer order, invoice or phone number, **When** the voice
   says it, **Then** the caller hears single digits in small groups.
5. **Given** a call that has just begun, **When** the caller says "Ja, Rechnung bitte",
   **Then** the conversation goes on in German. After only "Ja" it stays in English.
6. **Given** an answer with an amount or a date, **When** the voice says it, **Then** it
   sounds as people say it, for example "forty-nine euros ninety".

---

### User Story 2 - The voice says only what helps (Priority: P1)

As a caller, I want a direct answer without empty phrases or promises that are taken back.

**Why this priority**: It happens in nearly every turn.

**Independent Test**: Ask questions with and without a lookup, and ask for something that
isn't possible.

**Acceptance Scenarios**:

1. **Given** a request that must be looked up or done, **When** the voice acknowledges it,
   **Then** it says at most a few words, in changing wording, and names no result.
2. **Given** a question that the voice can answer itself, such as "what did you say?", or an
   acknowledgement in the answer before, **When** the voice answers, **Then** it starts with
   the answer.
3. **Given** a wish to be transferred, **When** the result isn't known yet, **Then** the
   voice doesn't say that the transfer will happen.
4. **Given** something that isn't possible, **When** the voice says so, **Then** it says
   it once and offers the best next step.
5. **Given** any answer, **When** it is spoken, **Then** the answer comes first and
   usually takes one or two sentences.

---

### User Story 3 - The voice listens like a person (Priority: P2)

As a caller, I want to notice that somebody is listening, and to get the time I need.

**Why this priority**: It makes calls feel natural, but a call works without it.

**Independent Test**: Explain a problem at length, stay silent after a question, and
interrupt an answer with a correction.

**Acceptance Scenarios**:

1. **Given** a caller who explains something, **When** they talk for a while, **Then**
   the voice makes a short listening sound now and then, and doesn't start to answer.
2. **Given** a question of the voice, **When** the caller is silent or looks for
   something, **Then** the voice stays silent until they speak or the application gives
   it something to say.
3. **Given** a voice that is speaking, **When** the caller interrupts, **Then** it stops
   at once, listens to the end and answers only the newest request.
4. **Given** a caller who says "stop" or "wait", **When** the voice stops, **Then** it
   adds no words.

### Edge Cases

- The caller's first words are only a single word, a name or a number in another language:
  the voice stays in English until a clear phrase or a whole sentence follows.
- The caller asks for another language, for example "Can we speak German?": the voice
  changes to it. That is a clear wish, not a stray word.
- A text conversation: the same language rule applies to what the user writes.
- The caller pauses in the middle of a number: the voice waits for the rest.
- A number has letters, such as "AB-1042": letters are said one by one, then the digits.
- The voice gets a remark or a check-in from the application during a silence: it says
  it. The silence rule covers only what the voice says by itself.
- A listening sound and an answer would overlap: the answer has priority.
- The application reports that work failed: the voice says it briefly and offers to try
  again, as today.
- An editor has stored own texts: they stay exactly as they are, and none of the new
  rules is added to them.

## Requirements

### Functional Requirements

- **FR-001**: The default texts MUST say that the conversation stays in the caller's
  language, and that a name, a number, an accent or a single word never changes it. Only
  a whole sentence in another language, or a clear request for one, does. Only at the start,
  before the caller has said a whole sentence, two or more clear words are enough.
- **FR-002**: The new language rule MUST be the same for the speaking voice and the
  agents behind it, and for text conversations. Nothing else in the text rules changes.
- **FR-003**: The default texts MUST allow at most a few words as an acknowledgement
  when something must be looked up or done, in changing wording, and not in two answers in a
  row. They MUST ask the voice to start with the answer otherwise, also when it can answer
  by itself.
- **FR-004**: The default texts MUST forbid announcing or promising a result, such as a
  transfer, before the application has reported it.
- **FR-005**: The default texts MUST ask for moderate, short listening sounds while the
  caller explains something, and never over an answer.
- **FR-006**: The default texts MUST ask the voice to give the caller time after a
  question, and not to repeat, rephrase or follow up because of silence.
- **FR-007**: The default texts MUST ask the voice to stop at once when interrupted, also
  in the middle of a word, to listen to the end, to answer only the newest request, and to
  add no words after "stop" or "wait".
- **FR-008**: The default texts MUST ask for order, invoice and phone numbers digit by
  digit in small groups, and for amounts and dates as people say them. No digit may be
  changed, added or left out.
- **FR-009**: The default texts MUST ask for one or two sentences with the answer first,
  and for a refusal that is said once with the best next step.
- **FR-010**: The command that hands work to the application MUST keep its wording for
  the voice model in use, and the sections for listening, interruptions and handing over
  work MUST keep their headings.
- **FR-011**: The default texts of the runtime and the console MUST stay equal.
- **FR-012**: The default voice instructions and the default voice platform rules MUST
  each grow by at most 25 percent through this change, and stay within the existing limits.
- **FR-013**: Texts that a workflow has stored itself MUST NOT change. The rules for
  progress, for handovers and for handing over work to the application MUST NOT change either.
- **FR-014**: The documentation of the default texts MUST describe the new behavior.

## Success Criteria

- **SC-001**: Automated tests find every rule of FR-001 to FR-009 in the default texts,
  and fail with the texts of today.
- **SC-002**: The tests for equal copies, limits, structure and stored texts pass.
- **SC-003**: The 20 simulated calls of runs 20 and 21, some of them in German, are repeated
  in `int` with the new texts. In all calls there is no wrong change of the language, no
  promise is taken back, every order number is correct, and the caller is heard. A phrase
  such as "I'll check that" comes before at most one in three answers. The maintainer
  records the result before the release.

## Assumptions

- The texts guide the voice model but can't force it. Automated tests prove what the
  model is told, and only the calls in `int` show what it does.
- "Length about as it is" means at most 25 percent more (FR-012).
- Small groups are groups of two or three digits.
- The greeting stays in English (FR-006 of feature 006).
- In feature 008, a sentence about a background sound stopped the voice model from
  hearing callers. Listening sounds are different and part of the provider's guide, but
  the check in `int` also confirms that callers are still heard.
- The check in `int` needs a deployment, so it follows the merge and precedes the release
  (constitution, Principle XVIII). The maintainer starts it.
- The application's own remarks during a wait can also sound like "I'll check that". They
  belong to issue #582, so the check says whether that change was deployed too.

## Non-goals

- Progress reports and the remarks during a wait (issue #582).
- Another voice model or a setting for the reply timing (issue #586).
- The simulated callers and how their calls are judged (issue #581).
- The default prompts of the Welcome, Routing and Goodbye agents.
