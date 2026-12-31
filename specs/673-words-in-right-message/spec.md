# Feature Specification: Every word of a simulated call stands in the message in which it is heard

**Issue**: [#673](https://github.com/PerfectThymeTech/allegro/issues/673)

**Restores**: FR-009 of [specs/363-voice-callers](../363-voice-callers/spec.md): the words of both
sides appear part by part, and each part names one speaker

**Observed behavior**: In the written conversation of a simulated voice call, the first words of an
answer often stand in the message before, sometimes under the wrong agent. This happened in 16 of the
20 calls of quality run 23 in `int`. The call itself sounds right.

**Expected behavior**: Every word stands in the message in which it is heard, under the agent that
said it. Stored conversations stay as they are.

```sdd-scope
{
  "repair": true,
  "expected": "Every word of a simulated voice call stands in the message in which it is heard, under the agent that said it, on both sides of the call.",
  "source": {
    "kind": "spec",
    "revision": "7b21a5887914c6e9bc26ded04ccadb29c2196e3f",
    "reference": "specs/363-voice-callers/spec.md#FR-009",
    "authority": "Approved spec of feature 363: the words of both sides appear part by part, and an interrupted part shows what was said up to then."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors, testers and judges read the corrected messages."},
    "intentChanged": {"value": "yes", "fact": "Feature 363 left a new agent's words in the message before when the agent goes on without a pause; issue 673 asks for the right agent there too."},
    "interaction": {"value": "no", "fact": "No page, control or fixed text changes; only the words inside the messages of new calls do."},
    "interface": {"value": "no", "fact": "No endpoint, event or field is added or changed; the times of the words are already sent."},
    "data": {"value": "no", "fact": "A stored message keeps its form, and stored conversations aren't changed."},
    "access": {"value": "no", "fact": "No role or permission changes."},
    "security": {"value": "no", "fact": "No check, secret or connection changes."},
    "privacy": {"value": "no", "fact": "The same words are stored for the same 30 days, and none of them in logs."},
    "breaking": {"value": "no", "fact": "Readers of a conversation get messages in the same form as before."},
    "destructive": {"value": "no", "fact": "Nothing that is stored is deleted or rewritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores today's behavior for new calls."}
  }
}
```

**Feature Branch**: `copilot/fix-simulated-voice-call-text`
**Created**: 2026-12-31
**Status**: Draft
**Input**: "Simulated voice calls show the first words of an answer in the message before"
Acceptance scenarios: the next sentence of the same agent, a change of the agent, the caller's side, an interruption, and words that were never heard

## What was observed

The written words arrive a little before their sound. A message is still open for up to one second
after its last sound, so early words of the next sentence join it. The code that builds the messages
was run with made-up sound. The agent always says "I'll check." and then "Invoice thirty, forty is due."

| Case | Shown today |
| --- | --- |
| Same agent, pause of 1.2 seconds, words 0.2 or 0.4 seconds early | "I'll check. Invoice thirty," and "forty is due." |
| Another agent, pause of 1.2 seconds, words 0.4 seconds early, change known before them | **Routing:** "I'll check. Invoice thirty," **Billing Desk:** "forty is due." |
| Another agent, change known only after the first words | The same wrong split |
| Another agent goes on after 0.1 seconds | One message, all under **Routing** |
| Words whose sound never comes | They join the message before |

In the second case the change of the agent was known in time. The words still went to the message
before, because it closed only after they had arrived.

## Clarifications

### Session 2026-12-31

Answers of @marvinbuss in [the comment on P673-1](https://github.com/PerfectThymeTech/allegro/pull/677#issuecomment-8255393658):

- Q: What happens to words whose sound was never heard, because the agent was interrupted or the call ended? → A: A phrase whose sound never started is left out. A phrase that broke off stays whole, so the words of that message can be a few off, as today, and the end of a call is nothing special (Q1: A, made smaller by @marvinbuss [with the approval](https://github.com/PerfectThymeTech/allegro/pull/677#issuecomment-8255990424); FR-004).
- Q: When another agent goes on with a pause of less than 0.3 seconds, does its text start a new message? → A: Yes, where the new agent's words start. This replaces agent decision Q20 of feature 363 for this case, and the time of the change is only as exact as the times of the words (Q2: A; FR-002, FR-005).
- Q: May a message still end in the middle of a sentence when the voice itself is silent there for a second or longer? → A: Yes. The rule of one second stays, and such a real pause doesn't count against the third criterion of the issue (Q3: A; FR-001, SC-002).
- Q: When is the new recorded run checked, and who starts it? → A: After the merge. @marvinbuss starts it in `int` after the next deployment and notes the result in issue 673. The automated tests are enough to merge (Q4: A; SC-002).

Settled by the agent after that round:

- Q: How are the new agent's first words recognized when there is no pause in the sound? → A: They are the first words that arrive after the change was announced, follow a complete sentence, and come after at least 0.4 seconds without new words. Otherwise the words stay with the first agent until the next pause (agent decision Q5; FR-002).
- Q: Who said the words after a pause, once the change was announced? → A: The new agent, as today. If the first agent still says a second sentence after a pause of 0.3 seconds, that sentence stands under the new agent, because nothing in the call tells them apart (agent decision Q6; FR-002).

## User Scenarios & Testing

### User Story 1 - Read an answer as it was heard (Priority: P1)

As an editor or tester, I want each message to hold exactly the words heard in it, so that I don't
take a wrong text for a fault of the voice.

**Independent Test**: Let the words of the next sentence arrive before the message before is closed.

**Acceptance Scenarios**:

1. **Given** a message that is still open, **When** the words of the next sentence arrive before
   their sound, and that sound starts after a silence of at least one second, **Then** all of them
   stand in the next message.
2. **Given** a pause of less than one second within an answer of one agent, **When** the answer goes
   on, **Then** it stays one message, as today.
3. **Given** a simulated caller who speaks twice, **When** its next words arrive early, **Then** the
   same rules hold for the caller's messages.

### User Story 2 - See the agent that said it (Priority: P1)

As an editor or tester, I want each word under the agent that said it, so that a handover doesn't
look wrong.

**Independent Test**: Repeat the test of User Story 1 with a change of the agent in between.

**Acceptance Scenarios**:

1. **Given** one agent hands over to another, **When** the new agent's first words arrive before the
   message before is closed, **Then** they stand in the new agent's message.
2. **Given** the first words arrive before the change of the agent is known, **When** their sound
   starts after it, **Then** they stand in the new agent's message.
3. **Given** the change of the agent is known, **When** the new agent goes on after a complete
   sentence with a pause of less than 0.3 seconds, **Then** a new message starts with its first word.

### User Story 3 - Interruptions and unheard words (Priority: P2)

As an editor or tester, I want no sentence that nobody heard in a later message or under another
agent, so that I and the judges see what really happened.

**Independent Test**: Interrupt an answer whose next phrase has already arrived.

**Acceptance Scenarios**:

1. **Given** an agent is interrupted, **When** words of its answer had arrived early, **Then** they
   don't appear in a later message or under another agent.
2. **Given** words whose sound never came, **When** a later answer starts, **Then** they don't join it.
3. **Given** the caller interrupts in the middle of a phrase, **When** the message is stored,
   **Then** it has that whole phrase, and none of the phrases whose sound never started.

### Edge Cases

- Words arrive late, after their sound has started or ended: they join the message in which they
  were heard, not the next one.
- One piece of the written words covers the end of one message and the start of the next: it isn't
  taken apart, because it has only one start and one end.
- The next words of a caller are dropped because the agent goes on: they aren't stored, as today.
- The voice makes a silence of a second or longer inside a sentence: the message ends there, as today.
- The times of the words jump inside a sentence although the sound goes on: it stays one message.
- The first agent says a second sentence after the change was announced: see decision Q6.

## Requirements

### Functional Requirements

- **FR-001 Right message**: Each word MUST stand in the message in whose sound it was heard, also if
  it arrives before that sound or before the message before is closed.
  A message still ends after one second of silence, also inside a sentence.
- **FR-002 Right agent**: Each word MUST stand under the agent that said it, also if the new agent
  goes on with a pause of less than 0.3 seconds. A new message then starts with its first word. The
  only exceptions are those of decisions Q5 and Q6.
- **FR-003 Both sides**: FR-001 MUST hold for Allegro and for the simulated caller.
- **FR-004 Interruptions and unheard words**: Words that arrived for a sound that never came MUST NOT
  join a later message or another agent. After an interruption, the phrases that still wait for their
  sound MUST be forgotten. The phrase that broke off stays whole, so the words of that message can be a
  few off, as today. The end of a call isn't treated specially.
- **FR-005 Times stay**: The start and stop of a message and of each stretch of speech MUST still
  come from the sound, except where a new agent goes on without a pause of 0.3 seconds: there the times
  of the words decide. The number of words before each stretch MUST fit the corrected messages.
- **FR-006 Stored conversations**: Conversations that are already stored MUST NOT change.
- **FR-007 Tests**: A test in which the words of the next sentence arrive before the message before
  is closed MUST fail before the change and pass after it, once with the same agent and once with a
  change of the agent.
- **FR-008 Documentation**: The maintained documentation MUST say how words are assigned to
  messages. Today it says that the words come without times.

### Not part of this change

- The sound of a call, when an agent answers, and how a handover works
- Conversations in writing and the Test page
- The rules and limits of the judges

## Success Criteria

- **SC-001**: Both tests of FR-007 fail before the change and pass after it.
- **SC-002**: In a new recorded run, no message ends in the middle of a sentence, except after an
  interruption or where the voice itself is silent for a second or longer. A person checks this after
  the merge.
- **SC-003**: The existing tests of voice calls pass.

## Assumptions

- The written words and the sound of one side arrive in the order in which they are said.
- The times of the words are good enough to tell a new sentence from the one before. The voice
  service gives no time for the sound itself. [research.md](research.md) says what is known, and the
  recorded run shows whether it holds.

Visual decision: nothing visual is added; the messages keep their look
Diagram decision: not required
