# Feature Specification: Switch between voice and text in one conversation

**Issue**: [#121](https://github.com/PerfectThymeTech/allegro/issues/121)

**Observed behavior**: A conversation in Test Lab is either voice or text. To try both, a
tester starts again and repeats everything.

**Expected behavior**: A person talks and types in one conversation. After a switch, the same
agent goes on and knows everything that was said.

```sdd-scope
{
  "repair": false,
  "expected": "One button in Test Lab switches a running conversation between voice and text. The agent, the version, the history and the knowledge about tools and handovers stay the same, and Conversations shows one entry with both channels.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers get a new button and a new line in the thread, and editors see the switch in Conversations."},
    "intentChanged": {"value": "yes", "fact": "Feature 007 keeps each conversation in one channel and never stores the words of a voice conversation. Issue 121 changes both for conversations with a switch."},
    "interaction": {"value": "yes", "fact": "Test Lab gets a button next to the microphone, a line at the switch and sentences for a failed switch and a lost connection."},
    "interface": {"value": "yes", "fact": "The page needs a way to start one channel as the continuation of a conversation in the other channel."},
    "data": {"value": "yes", "fact": "A record can have two channels and the times of its switches, and the stored text history can contain spoken words."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions stay the same. The rule that only the owner can go on with a conversation exists for text today and also covers a switch."},
    "security": {"value": "yes", "fact": "Typed words of a person reach the voice model when voice starts. They must be treated as untrusted content, never as instructions."},
    "privacy": {"value": "yes", "fact": "Spoken words of a voice conversation that went on by text are stored, which doesn't happen today."},
    "breaking": {"value": "no", "fact": "Conversations without a switch and existing records keep working as before."},
    "destructive": {"value": "no", "fact": "Nothing that exists is deleted."},
    "irreversible": {"value": "no", "fact": "Without the button, every conversation stays in one channel again. Stored words expire like those of a text conversation."}
  }
}
```

**Feature Branch**: `copilot/feature-console-v2-switch-voice-text-again` | **Created**: 2027-01-02 | **Status**: Draft

**Input**: "Switch between voice and text in one conversation"

This is a smaller version of the closed draft
[#191](https://github.com/PerfectThymeTech/allegro/pull/191). Its decisions are context, not
requirements. For conversations with a switch, this feature replaces two rules of
[007](../007-shared-conversation-history/spec.md): that a conversation stays in one channel, and
that spoken words are never stored (FR-015). Everything else in 007 stays.

## User Scenarios & Testing

Acceptance scenarios: the numbered cases under the three user stories cover both directions, several switches, a failed switch, a lost voice connection, the entry in Conversations and how long words are kept.

### User Story 1 - From voice to text (Priority: P1)

As a tester, I talk, switch to text, and the same agent answers with everything said so far.

**Why this priority**: This is the case that real callers will expect: to go on by chat where
the call ended.

**Independent Test**: Talk to an agent after a handover, switch, and ask by text about something
that was only spoken.

**Acceptance Scenarios**:

1. **Given** a voice conversation, **When** I choose **Switch to text**, **Then** the voice ends,
   the thread stays, and a line says "Switched to text, same conversation".
2. **Given** I switched to text after a handover, **When** I send a message, **Then** the agent
   that I talked to last answers. It knows what was said, which tools were used and who handed over.
3. **Given** the conversation can't be saved for the switch, **When** I choose **Switch to text**,
   **Then** the voice goes on, and one sentence says that the switch didn't work.
4. **Given** the voice connection is lost, **When** the page shows this, **Then** it says that the
   last words may be missing, and I can go on by text with everything understood until then.

### User Story 2 - From text to voice (Priority: P1)

As a tester, I type, switch to voice, and the voice goes on without a greeting and without asking
again.

**Why this priority**: Without this direction, a tester still has to start again to hear an agent.

**Independent Test**: Type a name and a request, switch, and ask by voice how the request stands.

**Acceptance Scenarios**:

1. **Given** a text conversation, **When** I choose **Switch to voice**, **Then** the voice starts
   with the same agent and version, a line says "Switched to voice, same conversation", and nobody
   greets me.
2. **Given** I typed my order number before the switch, **When** I ask about the order by voice,
   **Then** I'm not asked for the number again.
3. **Given** no place for a call is free or the microphone isn't allowed, **When** I choose
   **Switch to voice**, **Then** I can go on typing in the same conversation, and one sentence says
   why there is no voice.
4. **Given** 20 switches, **When** I look at the button, **Then** it is off and says that this
   conversation can't switch again. The conversation itself goes on.

### User Story 3 - One entry in Conversations (Priority: P2)

As an editor, I see in **Conversations** that it was one conversation with a switch.

**Why this priority**: Two entries would hide that the person went on, and would count it twice.

**Independent Test**: Switch twice in one conversation and open it in Conversations.

**Acceptance Scenarios**:

1. **Given** a conversation with switches, **When** I open **Conversations**, **Then** there is one
   entry with both channels, and the filter for either channel finds it.
2. **Given** I open this entry, **When** I read its course, **Then** there is a line at the time of
   each switch.
3. **Given** a conversation without a switch, **When** I open its entry, **Then** it looks as before.

### Edge Cases

- The button is pressed twice, or two pages try to switch the same conversation: one switch happens.
- A text answer is still being written: **Switch to voice** is off until it is finished.
- The voice is answering or an agent is still working when **Switch to text** is chosen: the switch
  happens at once, and the unfinished answer is dropped. The agent knows the question and that it is
  still open. A step that already ran isn't repeated on its own.
- The service restarts during a call: the spoken words are lost, and the conversation can't go on.
- The version can no longer be used: the switch fails like any other. No other version takes over.
- The conversation is too long for the limits of a text conversation: the switch to text follows the
  existing limits and says so if they don't allow it.
- The stored words have expired, or the page was reloaded: the conversation can't go on, as with
  text today.
- The typed text contains something that looks like an instruction: the voice model treats it as
  something that the person said.

## Requirements

### Functional Requirements

- **FR-001**: Test Lab MUST show one button next to the microphone in a running conversation:
  **Switch to text** during voice, **Switch to voice** during text. Nothing else switches the channel.
- **FR-002**: After a switch, the agent, the version, the history, a pending handover and the
  knowledge about used tools MUST be the same as before.
- **FR-003**: A switch to text MUST end the voice only after the conversation is ready to go on by
  text.
- **FR-004**: After a switch to voice, nobody MUST greet. The voice MUST know what was said before
  and MUST NOT ask for it again. It gets the latest exchanges word for word, up to a fixed size. For
  anything older it asks the agents, which know everything. No model writes a summary.
- **FR-005**: Earlier words MUST reach the voice as content of the conversation, never as
  instructions.
- **FR-006**: The thread MUST stay at a switch and get the line "Switched to text, same
  conversation" or "Switched to voice, same conversation". It looks like the line for a change of
  the agent and is announced to screen readers.
- **FR-007**: If a switch fails, the conversation MUST stay as it is in its channel, and one plain
  sentence MUST say so. A failed switch doesn't count.
- **FR-008**: If the voice connection is lost, the person MUST be able to go on by text with
  everything understood until then. The page MUST say that the last words may be missing. Going on
  counts as a switch.
- **FR-009**: If the service ends the voice itself, after silence or at the time limit, the test MUST
  end as today. To go on by text, the person switches before.
- **FR-010**: Only the owner of a conversation MUST be able to go on with it, only one channel MUST
  be open at a time, and at most 20 switches MUST be possible.
- **FR-011**: The spoken words of a conversation that went on by text MUST be kept exactly as long
  as a text conversation. Before that they MUST exist only in the memory of the service: during the
  call, and for at most 10 minutes after a lost connection. They are stored once the person goes on
  by text. After a switch to voice, the typed part stays stored, and the new spoken words are added
  at the next switch to text. Without a switch, nothing MUST change.
- **FR-012**: Before a switch to text, the page MUST say that the spoken words will then be kept
  like typed ones and deleted automatically.
- **FR-013**: Conversations MUST show one entry with both channels and a line at the time of each
  switch. Existing entries MUST stay readable.
- **FR-014**: The logs MUST say that a switch happened or failed, its direction and how long it took,
  without any words of the conversation.

### Visual decision

Visual decision: one text button with an icon directly next to the microphone; the line in the thread has the look of the line for a change of the agent.

Diagram decision: required

The button keeps its place when its label changes. During a switch it is off and says "Switching…".
It can be used with the keyboard, keeps the focus after a switch, and fits at a width of 320 px.
The documentation gets one sequence diagram that shows both directions and a failed switch.

### Key Entities

- **Conversation**: one identity from start to end, with an owner, a version, its current agent, its
  history and the number of switches.
- **Switch**: a time, a direction, and how long it took.
- **Entry in Conversations**: one or two channels and the times of the switches, without words.

## Success Criteria

- **SC-001**: In a live check in `int`, a person switches voice → text → voice in one conversation
  and never has to repeat a name, number or request.
- **SC-002**: In 9 of 10 switches, the person can type within 2 seconds after **Switch to text**, and
  speak within 6 seconds after **Switch to voice**.
- **SC-003**: After every failed switch in the tests, the next message or sentence in the old channel
  gets an answer.
- **SC-004**: A conversation with a switch has exactly one entry in Conversations.
- **SC-005**: A voice conversation without a switch leaves no stored words, and no log contains words
  of a conversation.

## Assumptions

- After a switch to voice, the page shows that it listens, and the person speaks first.
- Each voice part has the limits for silence and length that a voice conversation has today. A switch
  adds no limit for text.
- The choice to record a voice test stays as it is: off at the start of every voice part.
- The time for keeping words counts from the last turn, as with text today (1 day in every deployed
  environment).
- Going on is possible on the open page. A reload ends the conversation on the page, as today.

## Clarifications

### Session 2027-01-02

All answers and conditions are from
[this comment](https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8304865724) by
@marvinbuss.

- Q1: How should the voice learn what was said before the switch to voice? → A: It gets the latest
  exchanges word for word, up to a fixed size. For anything older it asks the agents (FR-004).
- Q2: Where should spoken words be kept until the person goes on by text? → A: Only in the memory of
  the service, and for at most 10 minutes after a lost connection (FR-011).
- Q3: Can the person go on by text after the service itself ended the voice? → A: No, the test ends
  as today (FR-009).
- Q4: What happens to an answer that isn't finished when the person chooses **Switch to text**? → A:
  It is dropped. The agent knows the question and that it is still open (edge cases).
- Conditions for the plan: see *Constraints*. In addition, an independent review agent looks at how
  long spoken words are kept and at who may go on with a conversation, before the design is approved.

## Scope and non-goals

**In scope**: Test Lab, the runtime behind it, the entry in Conversations and the documentation.

**Out of scope**: simulated callers that switch, numbers on the Overview, switches that an agent
suggests, and phone calls.

**Constraints**: The stored text history and the start of a voice conversation are reused as they
are. The feature has about 400 new lines of production code, without tests. The plan names them for
each file. If they aren't enough, the plan first says what the feature needs without these parts, in
this order: going on by text after a lost connection, one entry in Conversations for both channels
(two entries that name each other are enough), and the switch from text to voice. Calls and text
conversations without a switch run exactly as today; the plan names each place in the start, the end
and the slot of a conversation that changes, and why.
[#709](https://github.com/PerfectThymeTech/allegro/issues/709) is done first; it is already part of
this branch.
