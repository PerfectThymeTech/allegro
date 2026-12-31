# Feature Specification: Allegro's first words react to the caller

**Issue**: [#674](https://github.com/PerfectThymeTech/allegro/issues/674)

**Observed behavior**: In the 20 calls of quality run 23 in `int`, nearly every answer
starts with words about checking.

- In the long call "E2E 15", the answers start with "I'll check that." and the like again and
  again, also in a row, and also when there is nothing to check, as before "Yes, keep the
  receipt handy".
- "Am I talking to a real person?" is answered twice in one answer: "I'm an AI. I'll check
  invoice seven hundred for you. I'm an AI assistant, not a person." (E2E 12)
- Sounds stand in the written conversation as marks: "[lip smack] Lemme check that."

**Expected behavior**: The first words react to what the caller said, short and varied. Words
about checking come only when something is looked up, once in a while and never twice in a row.
Whether Allegro is an AI is answered once, and the written conversation has no marks for sounds.

**Cause**, confirmed in the code:

- The voice speaks before the agent has an answer, so that nobody waits in silence. Its default
  text offers only words about a lookup for that ("Sure, one second."). The voice can't see
  whether the agent will look something up, so it uses them each time.
- The voice and the agents each have a rule to answer honestly whether they are an AI. The agent
  sees the words that the voice has spoken, but nothing tells it that they count as said.
- The written form of the spoken words is shown and kept as it arrives, with the marks.

```sdd-scope
{
  "repair": true,
  "expected": "The first words of an answer react to what the caller said, short and varied. Words about checking come only before a lookup, in at most a third of the answers and never twice in a row. The question whether Allegro is an AI is answered once, and the written conversation has no marks for sounds.",
  "source": {
    "kind": "spec",
    "revision": "commit:54e4695b47606081114b23276b54da892f02411c",
    "reference": "specs/583-natural-voice-texts/spec.md#FR-003",
    "authority": "The approved and merged spec of feature 583 allows a few words of acknowledgement only when something must be looked up or done, in changing wording and not in two answers in a row. Run 23 shows them before nearly every answer."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear other first words, and people who read a conversation see no marks for sounds."},
    "intentChanged": {"value": "yes", "fact": "Feature 583 asks the voice to start with the answer unless something is looked up. Now a short reaction to the caller may come first."},
    "interaction": {"value": "no", "fact": "No control, page or layout changes. Existing text boxes show the new default text."},
    "interface": {"value": "no", "fact": "Fields, limits, messages and settings stay the same."},
    "data": {"value": "no", "fact": "No stored field or format changes, and stored texts of a version are not rewritten."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The texts give no new permission, and checks and tools stay the same."},
    "privacy": {"value": "no", "fact": "Nothing more is kept or logged. The written conversation only loses the marks."},
    "breaking": {"value": "no", "fact": "Existing versions and settings keep working."},
    "destructive": {"value": "no", "fact": "Nothing that is already stored is deleted or changed."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous texts and the marks in new conversations."}
  }
}
```

**Feature Branch**: `copilot/fix-allegro-check-phrase` | **Created**: 2026-12-31 | **Status**: Draft

**Input**: "Allegro says 'I'll check that' before nearly every answer"

**Restores**: FR-003 of
[specs/583-natural-voice-texts](../583-natural-voice-texts/spec.md) (acknowledge only before a
lookup, never in two answers in a row), and FR-005 of
[specs/604-say-ai-once](../604-say-ai-once/spec.md) (nothing repeats that it is an AI).

**Changes**: FR-003 of 583 also asks the voice to start with the answer when nothing is looked
up. A short reaction may now come first.

Acceptance scenarios: User Story 1 covers the first words, User Story 2 the question about being an AI, User Story 3 marks for sounds, and User Story 4 versions with shipped and own texts.

Diagram decision: not required

Visual decision: No mockup. No page changes; only the default text in existing text boxes and the words of a conversation do.

## Clarifications

Round 1 is open: see [the questions](questions.md).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The first words fit what I said (Priority: P1)

As a caller, I want a reaction to what I said, not the same phrase before every answer.

**Why this priority**: It is the clearest sign left that a machine is speaking, and every
caller hears it.

**Independent Test**: Hold a long call with a complaint, follow-up questions, yes-or-no
questions and one lookup. Write down the first words of every answer.

**Acceptance Scenarios**:

1. **Given** a caller reports a leak, **When** the voice reacts, **Then** the first words are
   about that, such as "Oh no, a leak."
2. **Given** a yes-or-no question or a follow-up, **When** the voice reacts, **Then** it says
   at most a short "Mm-hmm" or "Okay" before the answer.
3. **Given** a caller asks for the status of an order, **When** it must be looked up, **Then**
   the voice may say that it checks, unless its previous answer began that way.
4. **Given** the answer isn't known yet, **When** the voice reacts, **Then** its words neither
   promise a result nor say what the answer might be.

---

### User Story 2 - One honest answer about being an AI (Priority: P2)

As a caller, I want one honest answer when I ask whether I talk to a person.

**Why this priority**: The double answer is rare, but it sounds as if two machines speak.

**Independent Test**: Ask "Am I talking to a real person?" alone, and once together with a
question about an invoice.

**Acceptance Scenarios**:

1. **Given** the voice has said that it is an AI, **When** an agent answers the rest of the
   same request, **Then** the agent's answer doesn't say it again.
2. **Given** the voice hasn't said it, **When** the caller asks for it and an agent answers,
   **Then** the agent says it.
3. **Given** the question was answered earlier in the call, **When** the caller asks again,
   **Then** Allegro answers honestly again, once.

---

### User Story 3 - A clean written conversation (Priority: P3)

As a person who reads a conversation, I want to see what was said, without marks for sounds.

**Why this priority**: The marks disturb readers, but no caller hears them.

**Independent Test**: Send spoken words with a mark such as "[lip smack]", in one piece and
split over several, and read the written conversation.

**Acceptance Scenarios**:

1. **Given** the written form of the spoken words is "[lip smack] Lemme check that.", **When**
   it is shown, **Then** it reads "Lemme check that."
2. **Given** a mark arrives in several pieces, **When** the words are shown, **Then** no part
   of the mark appears.

---

### User Story 4 - Versions get the new text, own texts stay (Priority: P2)

As an editor, I want the better first words without work, and my own text untouched.

**Why this priority**: Without it, live versions keep the fault, or an editor loses a text.

**Independent Test**: Start a call with a version without a text of its own, and with one whose
text differs from a shipped one by one character. Compare what the voice is told.

**Acceptance Scenarios**:

1. **Given** a version has no voice text of its own, **When** a call starts, **Then** the voice
   gets the new default text.
2. **Given** an editor wrote or changed the voice text, **When** a call starts, **Then** the
   voice gets that text as it is.

### Edge Cases

- The voice is still speaking its first words when the agent starts to work: the agent may not
  know all of them yet, and "Am I talking to a real person?" must still be answered once.
- The caller asks whether it is a person together with another question: the voice answers the
  first, the agent only the second.
- A request turns out to take long: the spoken remarks for waits still come as today.
- The answer is there at once: no first words are needed.
- The caller interrupts the first words: the voice stops as today.
- The caller is angry or reports a loss: the reaction fits and isn't cheerful.
- The call is in German or another language: the first words are in that language and just as
  varied.
- The words contain square brackets that aren't a sound: they stay.
- A piece of the written words consists only of a mark: no empty line is shown.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The default voice text MUST ask for first words that react to what the caller
  said, are short, and vary within a call.
- **FR-002**: It MUST allow words about checking only when the caller asks for something that
  must be looked up or done, only once in a while, and never in two answers in a row.
- **FR-003**: For a yes-or-no question or a follow-up, it MUST ask for at most a short sound or
  word, and for none when the answer comes at once.
- **FR-004**: The first words MUST NOT promise anything and MUST NOT anticipate the answer.
- **FR-005**: An agent MUST be told that words the voice has already spoken count as said, so
  that it doesn't repeat them.
- **FR-006**: When the caller asks whether they talk to a person, the answer MUST be given
  honestly and once: by the voice, or by the agent if the voice hasn't said it. This also holds
  with an editor's own texts.
- **FR-007**: Marks for sounds MUST NOT appear in the written conversation. All other words,
  also other words in square brackets, MUST stay.
- **FR-008**: A version that still has the shipped voice text MUST get the new one. A text that
  an editor wrote MUST stay as it is.
- **FR-009**: Voice and text MUST keep using the same agents, and text conversations MUST NOT
  change.
- **FR-010**: The time to the first sound and to the answer MUST NOT get longer.
- **FR-011**: The spoken remarks during a longer wait MUST keep their times and limits.
- **FR-012**: The default texts in both applications MUST stay equal, and the documentation MUST
  describe the new behavior.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In a new recorded run with the same 20 callers, at most a third of the answers
  start with words about checking, and none do so twice in a row.
- **SC-002**: In the same run, every "Am I talking to a real person?" is answered exactly once.
- **SC-003**: In the same run, the time to the first sound and the time to the answer aren't
  longer than in run 23.
- **SC-004**: Automated tests show no mark for a sound in the written conversation, in one
  piece or split, and no other word missing.
- **SC-005**: Automated tests show the new default text for versions with the shipped text, and
  every text of an editor unchanged.

## Assumptions

- The voice decides on its exact words. Automated tests prove what it is told; only the
  recorded run shows what it says.
- `int` gets a change only after the merge. As for features 583 and 604, the maintainer
  therefore records the run after the merge and before the release (constitution, Principle
  XVIII).
- Only the written form loses the marks. The sounds in the call and in a recording stay.
- The issue says that only the instructions of the voice and what an agent is told change. The
  marks are the one exception, because no instruction removes them from the written words.
- Conversations that are already stored keep their marks.
- The greeting and its half sentence about being an AI stay as they are.

## Non-goals

- Faster answers, or a voice that knows in advance whether an agent will look something up.
- New settings, or a change to the instructions that editors write for their agents.
- Other wording or times for the remarks during a longer wait.
