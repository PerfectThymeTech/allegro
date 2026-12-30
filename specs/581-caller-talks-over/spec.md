# Feature Specification: Simulated callers listen to the end and say only their own words

**Issue**: [#581](https://github.com/PerfectThymeTech/allegro/issues/581)

**Observed behavior**: In 20 simulated voice calls in `int` (run 20, R15), the
turn-taking judge failed 12 of 17 calls, mostly because the agent stopped 1.5 to
3.4 seconds after the caller interrupted. Most of these interruptions weren't
meant. Callers described as patient talked over almost every answer. The voice
of the caller also said words that nobody gave it, and a short "Mm-hm" counted
as an interruption and as a turn that waits for an answer.

**Expected behavior**: A caller that doesn't interrupt on purpose lets the agent
finish, and then decides with everything it heard. Only the words given to it are
heard. A short listening sound while the agent speaks doesn't count against the
agent.

```sdd-scope
{
  "repair": true,
  "expected": "A simulated caller interrupts only on purpose and says only the words given to it, and a short listening sound while the agent speaks breaks no turn-taking rule and is no turn that waits for an answer.",
  "source": {
    "kind": "spec",
    "revision": "commit:5f81a56ff78713084dd65421cf1f6a0c043459af",
    "reference": "specs/363-voice-callers/spec.md#FR-005",
    "authority": "Approved and merged spec of issue 363: the setting of the caller decides how often it interrupts, and None never does."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Results of the turn-taking judge and the slowest answer that people read change for calls with listening sounds."},
    "intentChanged": {"value": "yes", "fact": "FR-006 to FR-008 of spec 155 count every sound of the caller; a listening sound becomes an exception."},
    "interaction": {"value": "no", "fact": "No page, control, setting or text is added or changed."},
    "interface": {"value": "yes", "fact": "The runtime keeps the words of a turn as said, and the console has no way today to tell it that they were dropped."},
    "data": {"value": "no", "fact": "Calls, results and judges are stored in the same form as before."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "yes", "fact": "The issue proposes to give the caller's words to its voice as an instruction, and these words can be influenced by what the service said."},
    "privacy": {"value": "no", "fact": "The same words go to the same voice model; nothing more is kept or logged."},
    "breaking": {"value": "no", "fact": "Calls of real callers and stored results work as before."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted; only words that were never spoken are dropped."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-simulated-callers-interruption`

**Created**: 2026-12-30

**Status**: Draft

**Input**: "[Bug]: Simulated callers talk over the agent, and the turn-taking judge blames the agent"

**Restores**: FR-004 and FR-005 of [`specs/363-voice-callers`](../363-voice-callers/spec.md).

**Changes**: how FR-006, FR-007, FR-008 and FR-011 of
[`specs/155-turn-taking-check`](../155-turn-taking-check/spec.md) treat a short
listening sound. Everything else in them stays.

Acceptance scenarios: a listening sound while the agent speaks is no interruption, no overlapping speech and no turn that waits (User Story 3).

## User Scenarios & Testing

### User Story 1 - The caller lets the agent finish (Priority: P1)

An editor runs simulated voice calls to learn how the agent performs. The agent
often says "I'll check that", pauses for more than a second, and goes on with the
answer. A patient caller must hear that answer and not talk over it.

**Why this priority**: This fault causes most of the wrong results, and callers
don't reach their goals because they ask the same question again.

**Independent Test**: Run a call with a stand-in for the voice model in which the
agent goes on after a pause, before the caller has started to speak.

**Acceptance Scenarios**:

1. **Given** the agent paused and the caller has prepared words but hasn't started
   to speak, **When** the agent is heard again and the caller doesn't interrupt on
   purpose, **Then** the prepared words are dropped and never heard, the caller
   listens to the end, and it decides again with everything it heard.
2. **Given** the caller is still deciding what to say after a pause, **When** the
   agent is heard again, **Then** the result of that decision is dropped in the
   same way.
3. **Given** the caller has already started to speak, **When** the agent is heard
   again, **Then** the caller finishes its words as today.
4. **Given** a caller that interrupts on purpose, **When** its moment comes,
   **Then** it interrupts at the same moments as today, and its words aren't
   dropped because the agent speaks.
5. **Given** the setting "None", **When** the agent pauses and goes on several
   times in one answer, **Then** the caller never talks over it.

---

### User Story 2 - Only the caller's words are heard (Priority: P2)

Someone who reads or hears a simulated call finds on the caller's side only what
the caller was meant to say.

**Why this priority**: Added lines such as "Hmm, checking that now." sound like the
service and confuse the agent, the judges and the reader.

**Independent Test**: Give the caller's voice words and check exactly what the
voice model receives. Then listen to calls in `int`.

**Acceptance Scenarios**:

1. **Given** the caller has words to say, **When** they are given to its voice,
   **Then** the voice is told to read exactly these words, without an introduction
   or explanation.
2. **Given** the caller has no words to say, **When** the call goes on, **Then** its
   voice says nothing about checking, waiting or work.
3. **Given** words that contain an order or the marks around the text to read,
   **When** they are given to the voice, **Then** they are only text to read.

---

### User Story 3 - A listening sound isn't held against the agent (Priority: P3)

Someone who reads the result of the turn-taking judge sees a fail only when the
agent broke a rule, not when the caller said "Mm-hm" and the agent rightly went on.

**Why this priority**: The rule is right for real interruptions; only this case
gives a wrong result.

**Independent Test**: Judge calls with fixed times in which the caller makes a
listening sound while the agent speaks.

**Acceptance Scenarios**:

1. **Given** the agent is speaking, **When** the caller only makes a short listening
   sound and the agent goes on, **Then** the judge counts no interruption, no
   overlapping speech and no repeated sentence.
2. **Given** the same call, **When** the slowest answer is worked out, **Then** the
   listening sound is no turn that waits for an answer.
3. **Given** the caller says real words over the agent, however short, **When** the
   agent goes on for too long, **Then** the judge still fails the call.
4. **Given** the agent is silent, **When** the caller answers with a short sound,
   **Then** it still counts as a turn that waits for an answer.

### Edge Cases

- The agent goes on again and again: the caller drops its words each time. The
  limits of minutes and the end by Allegro still end the call.
- Dropped words don't count as a turn of the caller, don't appear in the
  transcript, and aren't treated as said when the caller decides again.
- Sound of dropped words that arrives late isn't played, also not in front of the
  next words.
- A caller makes a listening sound and then goes on with real words: only the sound
  is left out. The real words are measured as today.
- Long words for the voice are given in several parts, in order and complete.
- The caller decided to end the call and the agent goes on before the goodbye:
  [NEEDS CLARIFICATION: is that decision dropped too?]

## Requirements

### Functional Requirements

- **FR-001 Drop**: If the agent is heard again before the caller has started to
  speak, and the caller isn't interrupting on purpose, the caller's prepared or
  still awaited words are dropped. They are never heard.
- **FR-002 Decide again**: After a drop, the caller listens until the agent has
  finished and decides again with everything it heard, including what came before
  the drop. Dropped words count neither as said nor as a turn.
- **FR-003 On purpose**: Interruptions on purpose happen at the same moments and as
  often as today, for every value of the setting.
- **FR-004 Exact words**: The caller's voice is told to read exactly the given
  words, without an introduction or explanation, and never to hand over work.
- **FR-005 Words stay text**: Nothing in the words can change how the voice behaves.
  [NEEDS CLARIFICATION: may the words be given to the voice as an instruction?]
- **FR-006 Listening sound**: A listening sound is recognized from its length and
  its few words, with one small list for the languages of the voices.
  [NEEDS CLARIFICATION: which words and what length?]
- **FR-007 Judge**: A listening sound that is heard at least partly while the agent
  speaks counts as no interruption, no overlapping speech and no turn that waits for
  an answer, also for the slowest answer.
- **FR-008 Documentation**: The maintained documentation describes when the caller
  drops its words, how its voice gets them, and what a listening sound is.

## Success Criteria

- **SC-001**: In tests with a stand-in for the voice model, a caller with the setting
  "None" talks over the agent in none of the calls, also when the agent pauses and
  goes on.
- **SC-002**: The existing tests for interruptions on purpose pass unchanged.
- **SC-003**: For every tested call with fixed times, a listening sound alone never
  leads to a fail and never changes the slowest answer.
- **SC-004**: In a new run of 20 calls in `int`, no caller described as patient
  starts to talk over an answer, and no line about checking or waiting is heard on
  the caller's side, unless it was given. A person checks this after deployment.

## Assumptions

- Nothing changes for calls of real callers.
- Results that are already stored keep their verdict. The slowest answer isn't
  stored but worked out when a call is shown, so it can become lower for old calls.
- The voice model can't guarantee exact reading. The provider's guide recommends
  playing prepared sound where exact words are required. This change follows the
  issue and uses the guide's reading form; SC-004 checks the result.
- One test for each point goes into the existing test files.

## Non-goals

- New settings for callers or judges, and new texts on pages.
- Another voice model, or prepared sound instead of the voice model.
- Changes to how fast the agent stops after a real interruption.

Visual decision: no new visual; the pages keep their structure and reading order.

Diagram decision: not required
