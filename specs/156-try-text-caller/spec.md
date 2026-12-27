# Feature Specification: Console v2 · Simulated callers: try one text conversation

**Feature Branch**: `copilot/feature-console-v2-simulated-callers`

**Issue**: #156

**Created**: 2026-12-27

**Status**: Draft

**Input**: [Console v2 · Simulated callers: try one text conversation](https://github.com/PerfectThymeTech/allegro/issues/156): an editor starts one conversation of a text caller and watches the caller and the agents write to each other.

```sdd-scope
{
  "repair": false,
  "expected": "An editor can start one conversation between a saved text caller and the live version, watch it turn by turn, end it within two seconds, and editors and testers can read the caller's last conversation",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors can start a conversation on the Simulated callers page, and editors and testers can read the last one"},
    "intentChanged": {"value": "yes", "fact": "Callers are only stored today; now a text caller can write to Allegro"},
    "interaction": {"value": "yes", "fact": "Adds a panel with a button, a live transcript, an end button and the last conversation"},
    "interface": {"value": "yes", "fact": "The runtime gets one small protected endpoint that writes the caller's next message"},
    "data": {"value": "yes", "fact": "The run of a caller, both sides of its conversation and the way it ended are stored"},
    "access": {"value": "no", "fact": "The editor and tester roles and the app's existing sign-in to the runtime apply; no role or grant is added"},
    "security": {"value": "yes", "fact": "A new endpoint sends a caller's instructions and the agents' answers to a model"},
    "privacy": {"value": "yes", "fact": "The caller's messages are a new kind of stored conversation text, kept with the name and ID of the editor who started it"},
    "breaking": {"value": "no", "fact": "Existing pages, endpoints, runs and stored callers stay valid"},
    "destructive": {"value": "no", "fact": "Conversations are only added; no stored caller or run is changed or deleted"},
    "irreversible": {"value": "no", "fact": "Without the evaluation setting nothing starts or is stored, and reverting the change removes the panel"}
  }
}
```

Acceptance scenarios: new cases for a conversation, its endings, the limits, a full runtime, errors, an unsaved or voice caller, the last conversation, roles and the missing setting, listed under the user stories below.

Visual decision: a panel beside the caller's editor, below it where the space is too narrow. Its header has the state, the elapsed time, the answering agent and **End conversation**. Below it, the agents' messages are on the left and the caller's on the right, each with name and time. This follows the issue's second image without the audio parts, the channel switch and the message field, because nobody types here.

Diagram decision: required

## Clarifications

### Session 2026-12-27

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) to apply the recommended option, in [this comment](https://github.com/PerfectThymeTech/allegro/pull/446#issuecomment-8119563673). No person answered these questions one by one.

- Q: When may a try start while a dataset run is going on? → A: Only when one of the engine's three places is free. Otherwise the page says that all test slots are in use (Q1, FR-004).
- Q: Who decides that the caller has reached its goal or gives up, and what does it know? → A: The caller itself, with each message, from its instructions and the conversation only. The success criteria are for the judges (Q2, FR-007).
- Q: What happens to a running conversation when the editor leaves or reloads the page? → A: It goes on. Whoever opens the caller sees it live, and every editor can end it (Q3, FR-011).
- Q: How many conversations of a caller should be kept? → A: All, as for dataset runs. #273 sets an expiry before the setting is switched on (Q4, FR-016).
- Q: How long may a message of the caller be? → A: 1 to 1,000 characters. Only the last message may be empty (agent decision Q5).
- Q: What happens with the message in which the caller says that it has reached its goal or gives up? → A: It is shown, but not sent, and doesn't count as a turn (agent decision Q6).
- Q: What if the caller reaches its goal in the last allowed turn? → A: It is asked once more after that turn, and goal reached or gave up wins over the limit (agent decision Q7).
- Q: What does **Last conversation** show when the runtime was full and the conversation never began? → A: The one before. The start counts as refused (agent decision Q8).
- Q: When have the agents ended the conversation? → A: When the Goodbye agent has answered (agent decision Q9).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Try a caller once (Priority: P1)

An editor starts one conversation and sees whether the caller behaves as described.

**Why this priority**: This is the first time a simulated caller talks to Allegro. Everything else builds on it.

**Independent Test**: Start a saved text caller with a stand-in for the model and follow the transcript to its end.

**Acceptance Scenarios**:

1. **Given** a saved text caller, **When** an editor chooses **Try one call**, **Then** the caller writes to the live version like a customer, following its instructions, mood and language.
2. **Given** a running conversation, **When** someone writes, **Then** the message appears with its time, and an agent's message also names the agent.
3. **Given** the caller has reached its goal or gives up, **When** the conversation ends, **Then** the page says which of the two.
4. **Given** the caller's limit of minutes or turns, **When** it is reached, **Then** the conversation ends and the page names that limit.
5. **Given** a caller with unsaved changes, **When** the editor looks at the button, **Then** it is off and says "Save the caller first."
6. **Given** a voice caller, **When** the editor looks at the button, **Then** it is off and says that voice calls come later.
7. **Given** no free slot, **When** the editor chooses **Try one call**, **Then** nothing starts or waits, and the page says "All test slots are in use. Try again in a minute."
8. **Given** an error, **When** the conversation stops, **Then** the page says so and offers to start again, and nothing is repeated by itself.

### User Story 2 - End a conversation (Priority: P1)

An editor stops the conversation after seeing enough.

**Why this priority**: A caller that goes wrong must not keep a slot or cause more cost.

**Independent Test**: End a conversation while an agent is still writing a slow answer.

**Acceptance Scenarios**:

1. **Given** a running conversation, also in the middle of an answer, **When** the editor chooses **End conversation**, **Then** it stops within two seconds and no further message is written.
2. **Given** an ended conversation, **When** the page shows it, **Then** it says that it was ended by hand and keeps the finished messages.

### User Story 3 - Read the last conversation (Priority: P2)

An editor or tester reads the last conversation of a caller, also after a reload.

**Why this priority**: People compare a caller's behavior with its description after the conversation.

**Independent Test**: Finish a conversation, reload the page as a tester and read it.

**Acceptance Scenarios**:

1. **Given** an earlier conversation, **When** someone opens **Last conversation**, **Then** it shows the messages, the result, the caller's version and the live version that ran.
2. **Given** no earlier conversation, **When** someone opens the caller, **Then** the page says so.
3. **Given** a tester, **When** they open the caller, **Then** they can read the last conversation but can't start or end one.
4. **Given** a user with neither role, **When** they try to start, end or read a conversation, **Then** the server refuses it.

### Edge Cases

- The slots fill up in the middle of a conversation: it waits for a free one, and the wait counts towards the caller's minutes.
- Another version goes live during a conversation: it ends, and the page says why.
- The app restarts during a conversation: it ends with an error and isn't repeated.
- The caller's message is empty, longer than 1,000 characters or unusable: the conversation ends with an error.
- An agent's answer tells the caller to change its role or limits: the instructions and limits stay the same.
- The agents end the conversation first, so the Goodbye agent has answered: it ends, and the page says that Allegro ended it.
- The caller is saved again during its conversation: the conversation keeps the version it started with.
- The caller is archived, or its version changed, between opening the page and the click: nothing starts, and the page says so.
- Two people start the same caller at once: only one conversation starts, and both see it.

## Requirements *(mandatory)*

### Functional Requirements

**Start**

- **FR-001 Start**: An editor can start one conversation of a saved text caller with the live version. It is a run with one item and has no scores.
- **FR-002 Off with a reason**: The button is off for unsaved changes ("Save the caller first.") and for a voice caller (voice calls come later). The server checks the same.
- **FR-003 One per caller**: A caller has at most one running conversation.
- **FR-004 Slots**: A try starts at once or is refused with "All test slots are in use. Try again in a minute." It never waits in a queue. Tries and dataset runs share the three places of the run engine, so a try starts only when one of them and a slot of the runtime are free.

**Conversation**

- **FR-005 Caller**: The caller writes each message from its instructions, mood, language and the conversation so far. Background and interruptions apply only to voice and aren't used.
- **FR-006 Boundaries**: The caller only writes to Allegro's own text endpoint and can't call tools. The agents' answers never change its instructions or limits.
- **FR-007 Goal**: With each message the caller itself says whether it goes on, has reached its goal or gives up. It decides from its instructions and the conversation only and never sees its success criteria. Its last message is shown, but not sent. Any other answer ends the conversation with an error.
- **FR-008 Limits**: The conversation ends at the caller's minutes, counted from its start, or turns. A turn is one message of the caller with the agents' answer. The greeting and the caller's last message don't count. The server counts, not the model. After the last turn the caller can still say that it has reached its goal or gives up; otherwise the ending is the limit of turns.
- **FR-009 End by hand**: **End conversation** stops a conversation within two seconds, also during an answer. Finished messages stay; the unfinished one is dropped.
- **FR-010 Errors**: An error ends the conversation, and the page offers to start again. A conversation is never repeated by itself.
- **FR-011 Leaving the page**: A running conversation goes on without the page. Whoever opens the caller sees it live, and every editor can end it.

**Reading**

- **FR-012 Transcript**: Messages appear one by one with their time, an agent's also with the agent's name.
- **FR-013 Last conversation**: Shows the newest conversation of the caller that got its greeting, however it ended, with its result, the caller's version and the live version that ran. Without one the page says so.
- **FR-014 Roles**: Editors start and end. Editors and testers read. Everyone else is refused on the server.

**Data and operation**

- **FR-015 Origin**: The conversations are marked `simulated_caller` and stay out of the numbers for real use.
- **FR-016 Stored text**: The messages of both sides are stored with the run. All conversations are kept, as for dataset runs. #273 sets an expiry before the setting is switched on.
- **FR-017 No content in logs**: Logs, traces and audit records hold no instructions or conversation text.
- **FR-018 Protected endpoint**: The endpoint that writes the caller's messages accepts only the management app, for a running conversation of a simulated caller, with limits on size and simultaneous requests.
- **FR-019 Availability**: The panel exists only in v2 and only with the evaluation setting. Without it nothing starts.
- **FR-020 Accessibility**: Everything works with the keyboard, in both themes and at 320 px. A screen reader announces new messages politely.
- **FR-021 Documentation**: Describe the panel, the flow with a diagram, the endpoint and the origin in the maintained documentation, and remove the note that no caller can be started.

### Key Entities

- **Caller run**: A run with one item: the caller and its version, the live version, who started it, start and end, and how it ended.
- **Message**: Who wrote it (the caller or a named agent), its text, order and time.
- **Ending**: Goal reached, gave up, limit of minutes, limit of turns, ended by hand, ended by Allegro, live version changed, or error.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor starts a saved text caller with one click and reads the finished conversation without leaving the page.
- **SC-002**: **End conversation** stops the conversation within two seconds in every test, also during a slow answer.
- **SC-003**: No conversation exceeds the caller's turns, or its minutes by more than two seconds.
- **SC-004**: Every ended conversation shows exactly one ending.
- **SC-005**: Known test text from the instructions and messages appears in no log, trace or audit record.
- **SC-006**: Every attempt to start or end as a tester, and to start, end or read without a role, is refused.

## Assumptions

- "The live version" is the published version when the conversation starts.
- The greeting comes first, as on the Test page.
- The agents use the same published tools as in any test conversation. The caller has none.
- The editor who started a conversation isn't the only one who can end it: every editor can.
- The runtime also keeps its own copy of the conversation, as for every text conversation today.
- All times use the console's shared time display.
- The evaluation setting stays off in every environment. Its reviews and switching it on belong to #273.

### Out of scope

- Voice callers (#363), runs with many callers (#167), drafts and older versions (#347), scores (#139),
  saving a conversation as a dataset case and switching channels (#121).
