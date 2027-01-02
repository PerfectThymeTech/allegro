# Feature Specification: Switch between voice and text in one conversation

**Issue**: [#121](https://github.com/PerfectThymeTech/allegro/issues/121)

**Observed behavior**: A conversation in Test Lab is either voice or text. To try both, a
tester starts again and repeats everything.

**Expected behavior**: A person who talks in Test Lab can go on by text in the same conversation.
The same agent goes on and knows everything that was said.

This is the first part of the issue. What was left out on purpose, and why, is in
[Scope and non-goals](#scope-and-non-goals).

```sdd-scope
{
  "repair": false,
  "expected": "One button in Test Lab switches a running voice conversation to text. The agent, the version, the history and the knowledge about tools and handovers stay the same. Conversations shows two entries that name each other.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers get a new button and a new line in the thread, and editors see in Conversations which two entries belong together."},
    "intentChanged": {"value": "yes", "fact": "Feature 007 keeps each conversation in one channel and never stores the words of a voice conversation. Issue 121 changes both for conversations with a switch."},
    "interaction": {"value": "yes", "fact": "Test Lab gets a button next to the microphone, a notice, a line at the switch and sentences for a failed switch."},
    "interface": {"value": "yes", "fact": "The page needs a way to end the voice with a switch and to start a text test that goes on with this conversation."},
    "data": {"value": "yes", "fact": "The stored text history can contain spoken words, and an entry in Conversations can name another entry."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions stay the same. The rule that only the owner can go on with a conversation exists for text today and also covers a switch."},
    "security": {"value": "yes", "fact": "A stored conversation with spoken words can be continued by its id. Only its owner may do this, and only with the same version."},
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

Acceptance scenarios: the numbered cases under the two user stories cover the switch, a failed switch and the two entries in Conversations. The edge cases and FR-011 cover how long words are kept.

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

### User Story 2 - Two entries that name each other (Priority: P2)

As an editor, I see in **Conversations** that a call went on by text.

**Why this priority**: Without the link, the two parts look like two conversations that have
nothing to do with each other.

**Independent Test**: Switch a call to text and open both entries in Conversations.

**Acceptance Scenarios**:

1. **Given** a call that went on by text, **When** I open its entry, **Then** a line at the end says
   that it went on by text and leads to the text entry.
2. **Given** I open the text entry, **When** I read its course, **Then** a line at the start says
   that it began as a call and leads back to the entry of the call.
3. **Given** a conversation without a switch, **When** I open its entry, **Then** it looks as before.

### Edge Cases

- The button is pressed twice: one switch happens.
- The voice is answering or an agent is still working: the switch happens at once, and the unfinished
  answer is dropped. The agent knows the question and that it is still open. A step that already ran
  isn't repeated on its own.
- The call is already ending, for example after **End**: the switch is refused, and nothing is stored.
- Something new is said or done while the words are being saved: it is saved too, so text has
  everything that was understood until the voice ended. Saving takes at most 4 seconds in total. After
  that, the switch is refused and the voice goes on.
- It isn't clear whether the words were saved, or they were saved and the switch is then refused: the
  voice goes on, and the sentence says that the words may have been kept. Another try saves
  everything again, and text never starts with the words of an earlier try.
- The call ends by itself while the words are being saved, for example because the connection is lost:
  the test ends as today and text doesn't start. The words may have been kept, as the notice said.
- **End** is chosen while the words are being saved: the test ends as today and text doesn't start.
- The words are saved and the voice has ended, but text can't start: the thread stays, one sentence
  says so, and the button tries again.
- The draft that the call used was changed during the call: it can't go on by text, because no other
  version may take over. The voice has ended by then, and the page says why.
- The voice connection is lost, or the service restarts during a call without **Switch to text**: the
  test ends as today, and the spoken words are gone.
- The conversation is too long for the limits of a text conversation: the switch is refused, and the
  voice goes on.
- Nobody writes after the switch: there is no text entry yet. The line in the entry of the call is
  there, and behind it Conversations says that the conversation isn't available. The same happens
  when one of the two entries has expired.
- The stored words have expired, or the page was reloaded: the conversation can't go on, as with
  text today.

## Requirements

### Functional Requirements

- **FR-001**: During a call, Test Lab MUST show one button next to the microphone: **Switch to
  text**. Nothing else switches the channel. During text, there is no such button.
- **FR-002**: After a switch, the agent, the version, the history, a pending handover and the
  knowledge about used tools MUST be the same as before. Nobody greets again.
- **FR-003**: A switch MUST end the voice only after everything that was understood until then is saved
  for text.
- **FR-006**: The thread MUST stay at a switch and get the line "Switched to text, same
  conversation". It looks like the line for a change of the agent and is announced to screen readers.
- **FR-007**: If the words can't be saved, the voice MUST go on, and one plain sentence MUST say that
  the switch didn't work. If text can't start after that, the thread MUST stay, and one plain
  sentence MUST say why.
- **FR-009**: If the service ends the voice itself, after silence or at the time limit, the test MUST
  end as today. To go on by text, the person switches before.
- **FR-010**: Only the owner of a conversation MUST be able to go on with it, only with the same
  version, and only one channel MUST be open at a time. A conversation can switch once.
- **FR-011**: The spoken words of a conversation that went on by text MUST be kept exactly as long
  as a text conversation. Until **Switch to text** is chosen, they MUST exist only in the memory of the
  service, and only during the call. Words that were saved by a try that failed MUST expire after the
  same time, and nobody can go on with them. Without a switch, nothing MUST change.
- **FR-012**: Before a switch, the page MUST say that the spoken words and the results of tools are kept
  like typed ones from the moment when **Switch to text** is chosen, also if the call then ends, and
  that they are deleted automatically.
- **FR-013**: Conversations MUST show two entries for a call that went on by text. The text entry
  starts with the first message. Each entry MUST have a line at the switch that leads to the other
  one. Existing entries MUST stay readable.
- **FR-014**: The logs MUST say that a switch happened or failed and how long it took, without any
  words of the conversation.

FR-004, FR-005 and FR-008 belonged to the parts that were left out. Their numbers stay reserved.

### Visual decision

Visual decision: one text button with an icon directly next to the microphone; the line in the thread has the look of the line for a change of the agent.

Diagram decision: required

During a switch, the button is off and says "Switching…". It can be used with the keyboard and fits
at a width of 320 px. After the switch, the focus is in the text field. The documentation gets one
sequence diagram that shows a switch and a failed switch.

### Key Entities

- **Conversation**: a call and the text that follows it, with one owner, one version, its current
  agent and its history.
- **Switch**: a time and how long it took.
- **Entry in Conversations**: one channel and, after a switch, the other entry. It has no words.

## Success Criteria

- **SC-001**: In a live check in `int`, a person switches from voice to text and never has to repeat
  a name, number or request.
- **SC-002**: In 9 of 10 switches, the person can type within 2 seconds after **Switch to text**.
- **SC-003**: In the tests, after every switch whose words couldn't be saved, the next spoken
  sentence gets an answer.
- **SC-004**: After the first text message, a call that went on by text has exactly two entries in
  Conversations, and each one leads to the other.
- **SC-005**: A voice conversation without a switch leaves no stored words, and no log contains words
  of a conversation.

## Assumptions

- A switch adds no limit for text.
- The voice part is recorded only if the person chose this before the call, as today.
- The time for keeping words counts from the last turn, as with text today (1 day in every deployed
  environment).
- Going on is possible on the open page. A reload ends the conversation on the page, as today.

## Clarifications

### Session 2027-01-02

Q1 to Q4 and the conditions for the plan are from
[this comment](https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8304865724), Q5 is from
[this one](https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8305565217), and Q7 to Q9
with the limit of 500 lines are from
[this one](https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8306149937), all by
@marvinbuss.

- Q1: How should the voice learn what was said before the switch to voice? → A: It gets the latest
  exchanges word for word, up to a fixed size. For anything older it asks the agents. This is for
  later, because the switch to voice was left out.
- Q2: Where should spoken words be kept until the person goes on by text? → A: Only in the memory of
  the service (FR-011). The 10 minutes after a lost connection are for later, because that part was
  left out.
- Q3: Can the person go on by text after the service itself ended the voice? → A: No, the test ends
  as today (FR-009).
- Q4: What happens to an answer that isn't finished when the person chooses **Switch to text**? → A:
  It is dropped. The agent knows the question and that it is still open (edge cases).
- Q5: Which parts should be built now, as all of them need about 885 new lines instead of 400? → A:
  Only the switch from voice to text, with two entries that name each other, and at most 460 new
  lines. The other parts get no issue for now. The spec says that they were left out on purpose, and
  why.
- Q6: What does Conversations show when nobody writes after the switch? → A: Only the entry of the
  call, with its line. An empty text entry would be a conversation that never took place (agent
  decision Q6).
- Q7: What should happen if something new is said or done while the conversation is being saved for
  text? → A: Directly before the voice ends, the saved conversation is compared with the current one.
  If something is new, it is saved again, for at most 4 seconds in total. After that, the switch is
  refused and the voice goes on. The sentence that the agent is just saying doesn't count (FR-003).
- Q8: What should happen if the store gave no clear answer and the person tries again later in the
  call? → A: Each try saves a new copy, and an unclear answer counts as failed. An older copy can stay
  until its time is over, but nobody can go on with it (FR-011).
- Q9: What should happen if the call ends by itself while the conversation is being saved? → A: The
  test ends as today. The notice says in advance that the words are kept from the moment of pressing
  (FR-012).
- The limit is 500 new lines instead of 460, so that the comparison of Q7 fits. Above that, the work
  stops and the maintainer is asked.
- Conditions for the plan: see *Constraints*. In addition, an independent review agent looks at how
  long spoken words are kept and at who may go on with a conversation, before the design is approved.

## Scope and non-goals

**In scope**: The switch from voice to text in Test Lab, the runtime behind it, two entries in
Conversations that name each other, and the documentation.

**Left out on purpose**: The issue also asks for these parts. The maintainer decided on 2027-01-02
not to build them now (Q5), and there is no issue for them yet.

- The switch from text to voice, and with it several switches in one conversation and their limit
  of 20.
- Going on by text after a lost voice connection.
- One entry in Conversations for both channels. Two entries that name each other are enough.

Why: The whole feature needs about 885 new lines by estimate, but it was meant to stay at about 400.
The switch from voice to text needs 410 by count. It is the main case, because callers will expect to
go on by chat where the call ended.

**Out of scope**, as the issue says: simulated callers that switch, numbers on the Overview, switches
that an agent suggests, and phone calls. On the Overview, a call that went on by text therefore counts
as two conversations.

**Constraints**: The stored text history is reused as it is. The feature has at most 500 new lines of
production code, without tests, and the plan names them for each file. Calls and text conversations
without a switch run exactly as today; the plan names each place in the start, the end and the slot
of a conversation that changes, and why. An independent review agent looks at how long spoken words
are kept and at who may go on with a conversation, before the design is approved.
[#709](https://github.com/PerfectThymeTech/allegro/issues/709) is done first; it is already part of
this branch.
