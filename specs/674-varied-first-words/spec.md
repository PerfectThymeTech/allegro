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

Acceptance scenarios: User Story 1 covers the first words, User Story 2 the question about being an AI, User Story 3 marks for sounds, and User Story 4 the new default and stored texts.

Diagram decision: not required

Visual decision: No mockup. No page changes; only the default text in existing text boxes and the words of a conversation do.

## Clarifications

### Session 2026-12-31

@marvinbuss answered round 1 (`P674C1`, [the questions](questions.md)) in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/679#issuecomment-8255425965):

- Q: Which words count when the recorded run is checked for "at most a third, and never twice in
  a row"? → A: Only the voice's own first words, wherever they mention checking, also after a
  reaction. Remarks during a longer wait are a separate number. (Q1: A)
- Q: From where should marks such as "[lip smack]" disappear? → A: Everywhere the words are
  written, for Allegro and the caller. A short, fixed list of known sounds is enough. (Q2: A)
- Q: When does the recorded run count as "not longer" than run 23? → A: When the times that half
  of the answers keep are at most 0.3 seconds longer. (Q3: A)
- Q: Should a version that has stored an exact, unchanged copy of an earlier shipped voice text
  also get the new one? → A: No. As in feature 583, only a version without a stored text gets it,
  because a published version should not change by itself. An editor can choose "Restore
  default". This replaces the fourth acceptance criterion of the issue. (Q4: B)
- Instruction in the same comment: The new voice text isn't longer than the present one. It has
  examples of good first words for a problem, a thank-you, a yes-or-no question and a number that
  was given, and makes clear that they are examples and not phrases to repeat.

Settled by the agent, for the approval to confirm:

- Q: Which sounds are on the fixed list? → A: Sounds of the mouth, breath and throat, laughter and
  noise, in English and in square brackets, such as lip smack, click, sigh, inhale, laughs, cough,
  clears throat and background noise. The plan has the full list. (agent decision Q5)
- Q: Does a piece that is only a mark count as words? → A: No. It counts like a blank piece today,
  so a cough alone neither starts a request nor interrupts Allegro. (agent decision Q6)
- Q: What does an agent say when the voice has already answered the only question? → A: It asks
  in a few words how it can help. (agent decision Q7)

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

### User Story 4 - The default gets better, stored texts stay (Priority: P2)

As an editor, I want the better first words where I use the default, and every stored text
untouched.

**Why this priority**: Without it, versions that use the default keep the fault, or an editor
loses a text.

**Independent Test**: Start a call with a version without a stored voice text, with one that
stored an exact copy of an earlier default, and with one that has a text of its own. Compare what
the voice is told.

**Acceptance Scenarios**:

1. **Given** a version has no stored voice text, **When** a call starts, **Then** the voice gets
   the new default text.
2. **Given** a version has a stored voice text, also an exact copy of an earlier default, **When**
   a call starts, **Then** the voice gets that text as before.
3. **Given** a version has such a copy, **When** an editor chooses "Restore default" and
   publishes, **Then** the voice gets the new default text.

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
- A piece of the written words consists only of a mark: no empty line is shown, the piece doesn't
  count as words, and the caller's other words stay part of the request.
- The caller asks only whether it is a person, and the voice has answered: the agent asks briefly
  how it can help.
- The greeting has said that Allegro is an AI, and the caller asks later: the question still gets
  an answer.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The default voice text MUST ask for first words that react to what the caller
  said, are short, and vary within a call.
- **FR-002**: It MUST allow words about checking only when the caller asks for something that
  must be looked up or done, only once in a while, and never in two answers in a row. This is
  about the voice's own first words, wherever in them it mentions checking.
- **FR-003**: For a yes-or-no question or a follow-up, it MUST ask for at most a short sound or
  word, and for none when the answer comes at once.
- **FR-004**: The first words MUST NOT promise anything and MUST NOT anticipate the answer.
- **FR-005**: An agent MUST be told that words the voice has already spoken count as said, so
  that it doesn't repeat them.
- **FR-006**: When the caller asks whether they talk to a person, the answer MUST be given
  honestly and once: by the voice, or by the agent if the voice hasn't said it. This also holds
  with an editor's own texts.
- **FR-007**: Marks for sounds MUST NOT appear anywhere the words of a new voice conversation are
  written: where people read them, in what is kept, and in what agents and judges read. This
  holds for the words of Allegro and of the caller. A short, fixed list names the known sounds.
  All other words, also other words in square brackets, MUST stay.
- **FR-008**: A version without a stored voice text MUST get the new default. A stored voice text
  MUST stay as it is, also an exact copy of an earlier default. "Restore default" MUST lead to
  the new one.
- **FR-009**: Voice and text MUST keep using the same agents, and text conversations MUST NOT
  change.
- **FR-010**: The time to the first sound and to the answer MUST NOT get longer. A recorded run
  meets this when the times that half of the answers keep are at most 0.3 seconds longer than in
  run 23.
- **FR-011**: The spoken remarks during a longer wait MUST keep their times and limits.
- **FR-012**: The default texts in both applications MUST stay equal, and the documentation MUST
  describe the new behavior.
- **FR-013**: The new default voice text MUST NOT be longer than the present one, and MUST keep
  the rules of feature 583 that this feature doesn't change. It MUST give an example of good
  first words for each of four situations: a problem, a thank-you, a yes-or-no question and a
  number that was given. It MUST say that these are examples and not phrases to repeat.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In a new recorded run with the same 20 callers, the voice's own first words mention
  checking in at most a third of the answers, and never in two answers in a row. The remarks
  during longer waits are reported as a separate number.
- **SC-002**: In the same run, every "Am I talking to a real person?" is answered exactly once.
- **SC-003**: In the same run, the times that half of the answers keep are at most 0.3 seconds
  longer than in run 23: to the first sound, and to the answer with a handover (2.4 seconds in
  run 23) and without one (1.6 seconds).
- **SC-004**: Automated tests show no mark for a sound in the written conversation, in one
  piece or split, and no other word missing.
- **SC-005**: Automated tests show the new default text for a version without a stored one, and
  every stored text unchanged, also an exact copy of an earlier default.
- **SC-006**: An automated test shows that the new default voice text isn't longer than the
  present one and has the four examples.

## Assumptions

- The voice decides on its exact words. Automated tests prove what it is told; only the
  recorded run shows what it says.
- `int` gets a change only after the merge. As for features 583 and 604, the maintainer
  therefore records the run after the merge and before the release (constitution, Principle
  XVIII).
- Only the written form loses the marks. The sounds in the call and in a recording stay.
- A version with a stored copy of an earlier default keeps the old first words until an editor
  chooses "Restore default". The maintainer does that in `int` before the recorded run.
- The issue says that only the instructions of the voice and what an agent is told change. The
  marks are the one exception, because no instruction removes them from the written words.
- Conversations that are already stored keep their marks.
- The greeting and its half sentence about being an AI stay as they are.

## Non-goals

- Faster answers, or a voice that knows in advance whether an agent will look something up.
- New settings, or a change to the instructions that editors write for their agents.
- Other wording or times for the remarks during a longer wait.
