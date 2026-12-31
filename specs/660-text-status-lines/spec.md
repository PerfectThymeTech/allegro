# Feature Specification: Status lines in text never make an answer later

**Issue**: [#660](https://github.com/PerfectThymeTech/allegro/issues/660)

**Observed behavior**: In a text conversation, an agent writes lines such as "Status: I'm
looking into your request for order 4711." Each line needs a request to the model of its own,
and the agent needs another one to go on. In `int` on 31 December, with agents without tools,
answers with a handover took 5.3 to 9.3 seconds. The requests for status lines took 1.2 to 5.7
seconds of that. A turn without a handover and without a status line took 2.0 and 2.6 seconds.

**Expected behavior**: A status line never makes the answer later. The application itself shows
short, clear cues from what it knows: that an agent is working, which agent took over and which
tool is running. No cue repeats what the answer says a moment later.

**Cause**, confirmed in the code:

- Agents in text have a tool for progress reports. The default text rules ask for a report before
  every tool, again for its outcome, and when the agent needs something from the user.
- Every call of a tool costs one more request to the model, also a call that only writes a status line.
- Agents in voice calls don't have this tool since #582. Text kept it.
- Without a report, Test Lab shows nothing between a message and its answer.

```sdd-scope
{
  "repair": true,
  "expected": "In a text turn with a handover between agents without tools, the model gets only the requests for the handover and for the answer. The application itself shows that an agent is working, which agent took over and which tool is running, and no status line makes the answer later.",
  "source": {
    "kind": "contract",
    "revision": "a8da86c3f58335ced23bd2ca9469a550dd6c55e8",
    "reference": "specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027",
    "authority": "The implemented contract of feature 007 says that no system message is shown on a handover and that the test page shows the active agent without a row in the conversation. The status lines that agents write around a handover go against its purpose. The rest of the change goes beyond it."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "People in a text conversation get answers sooner and see other cues while they wait."},
    "intentChanged": {"value": "yes", "fact": "Feature 006 requires progress reports of the agents in text and forbids updates of the system itself. The issue reverses both for text."},
    "interaction": {"value": "yes", "fact": "Test Lab shows a cue of the application while a text answer is on its way, in place of the status lines of agents."},
    "interface": {"value": "yes", "fact": "The text channel no longer sends progress messages of agents, and a client can ask for a signal when a tool starts and ends."},
    "data": {"value": "no", "fact": "No stored field or format changes. Stored texts of agents and status entries in stored conversations stay as they are and stay readable."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched, and names stay limited to the roles that may see them today."},
    "security": {"value": "no", "fact": "Permits, connections and checks stay the same, and agents get no new ability."},
    "privacy": {"value": "no", "fact": "A cue holds no words of the conversation and no input or result of a tool, and is not stored or logged."},
    "breaking": {"value": "no", "fact": "Clients of the text channel already have to ignore progress messages they do not know. Existing versions and clients keep working."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-status-lines-in-conversations` | **Created**: 2026-12-31 | **Status**: Draft

**Input**: "[Bug]: Status lines in text conversations make answers up to twice as slow"

**Restores**: the quiet handovers (FR-026) of
[specs/007-shared-conversation-history](../007-shared-conversation-history/spec.md) for text.

**Changes for text conversations only**:

- FR-018, FR-019, FR-021, FR-040 and SC-004 of
  [specs/006-modality-aware-agents](../006-modality-aware-agents/spec.md): the application shows its
  own cues, and agents in text no longer report progress. They say what they need, and what failed, in
  their answers.
- FR-008 and SC-003 of [specs/582-quiet-voice-waits](../582-quiet-voice-waits/spec.md), which left
  text as it was.

## Clarifications

### Session 2026-12-31

- Q: While someone waits for a text answer in Test Lab, does the cue use only moving dots and names, or also short sentences? → A: Dots, then the name of the agent and of the tool, and seconds after 3 seconds. No sentences. The dots start as soon as the message is sent, and a handover from one agent to the next is visible while it happens, not only when the turn is finished (Q1 A, [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/662#issuecomment-8241148052); FR-005, FR-006, FR-009).
- Q: What do text clients other than Test Lab, such as a website chat, learn about a running tool? → A: A client can ask for a signal when a tool starts and ends. The guide advises a neutral cue for callers, without names of agents or tools (Q2 A, [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/662#issuecomment-8241148052); FR-007, FR-012, FR-014).
- Q: Do agents in text lose progress reports completely, as in voice? → A: Completely, for every published version. An agent still says in its answer that it needs something or that something failed. A stored text that still asks for reports gets one added sentence that turns this off (Q3 A, [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/662#issuecomment-8241148052); FR-002, FR-003, FR-004).
- Q: How do the comparison of a replay and the automatic move from Welcome to Routing fit in? → A: The comparison keeps its own words and shows no cue (agent decision Q6). The automatic move comes right after the greeting. It shows like a handover only if a message already waits (agent decision Q8). It needs no request to the model and doesn't count in SC-001 (agent decision Q7).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Get the answer without waiting for status lines (Priority: P1)

Someone asks about an order in a text conversation. Welcome hands over to the right agent, and
the answer comes next. No time goes into lines that say that somebody is looking into it.

**Why this priority**: The lines cost up to half of the waiting time and more.

**Independent Test**: Hold a conversation with a handover between agents without tools and count
the requests to the model.

**Acceptance Scenarios**:

1. **Given** agents without tools, **When** a turn has one handover, **Then** the model gets
   exactly two requests: one for the handover and one for the answer.
2. **Given** agents without tools, **When** a turn has no handover, **Then** the model gets
   exactly one request.
3. **Given** a published version whose texts still ask for progress reports, **When** someone
   writes in text, **Then** the conversation works, and no agent writes a status line.
4. **Given** an agent needs an order number or a tool failed, **When** it answers, **Then** the answer
   itself says so.

### User Story 2 - See what is going on while waiting (Priority: P2)

A tester sends a message in Test Lab and sees at once that an agent is working on it. A handover to
another agent and a running tool are visible while they happen. It goes away when the answer begins.

**Why this priority**: Without the lines, a wait of several seconds would look like a fault.

**Independent Test**: Ask one question that needs a handover and a slow tool, and watch the cue.

**Acceptance Scenarios**:

1. **Given** a text test, or no test yet, **When** the tester sends a message, **Then** the dots show at
   once, also while the test still starts.
2. **Given** a cue is shown, **When** another agent takes over, **Then** the cue shows from which
   agent to which one at that moment, before the answer begins.
3. **Given** a tool runs, **When** it takes longer, **Then** the cue shows the tool until it is done
   or fails.
4. **Given** a cue is shown, **When** the first words of the answer appear, **Then** the cue is gone,
   and no row of it stays in the conversation.
5. **Given** a cue is shown, **When** the turn fails or the test ends, **Then** the cue is gone, and
   the existing message says what happened.

### User Story 3 - Follow the wait with a screen reader or without motion (Priority: P3)

A tester with a screen reader hears once that the request is being worked on. A tester who asked
for reduced motion gets the same information without movement.

**Why this priority**: The cue must not disturb the conversation it describes.

**Independent Test**: Go through a turn with reduced motion and read the announcements.

**Acceptance Scenarios**:

1. **Given** a message was sent, **When** the agents work on it, **Then** a screen reader says
   "Checking" once, also when agents or tools change.
2. **Given** reduced motion is on, **When** a cue is shown, **Then** nothing moves, and the cue is
   still recognizable.

### Edge Cases

- **Several messages in a row**: the cue belongs to the oldest message without an answer and starts
  again for the next one.
- **Several handovers**: the cue shows only the newest one.
- **Several tools at the same time**: the cue shows the one that started last and is still running.
- **Message before the end of the greeting**: Welcome hands over to Routing by itself after the greeting.
  If a message already waits then, the cue shows this like a handover. Otherwise nothing shows.
- **Handover that is refused**: the cue keeps the present agent.
- **Words before a handover or a tool**: they are part of the answer, as today. The cue comes back
  when a tool starts or another agent takes over after them.
- **Condensed conversation**: the row that says that older parts were condensed stays.
- **An agent tries to report anyway**: at most that one message fails with the usual notice, and the
  conversation goes on, as in voice.
- **Old conversations**: status entries that were stored before stay readable and count as before.
- **Clients that don't know the new cues**: they get the same answers as before.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 No extra request**: A cue MUST NOT cause a request to the model and MUST NOT delay the
  answer.
- **FR-002 Reports by agents**: Agents in text MUST NOT be able to report progress, in any version.
- **FR-003 Default rules**: The default text rules MUST NOT ask for progress reports. They MUST ask the
  agent to say in its answer what it needs from the user, and what failed. The rules in the runtime and
  in the management application MUST stay the same.
- **FR-004 Stored texts**: A stored text of an agent that still asks for reports MUST NOT break a
  conversation, a publication or the start of the application. In text, such an agent gets one added
  sentence that turns reports off and asks for the same in the answer. Nothing stored is rewritten.
- **FR-005 Cues of the application**: Test Lab MUST show moving dots as soon as a message is sent, also
  while the test still starts. A handover and a running tool MUST be visible while they happen, not
  only when the turn is finished.
- **FR-006 Words**: A cue MUST consist only of dots, names and seconds, without sentences. After a
  handover it names the agent before and the agent after. While a tool runs it names the agent and the
  tool. After 3 seconds it adds the whole seconds since the message was sent or, if an earlier message
  was still being answered, since that answer ended.
- **FR-007 Names**: In Test Lab, the names of agents and tools MUST follow the existing rule: editors
  see them, other testers see "Agent" and "Tool". For callers in other clients, the guide MUST advise
  a neutral cue without names.
- **FR-008 Tool**: The cue for a tool MUST show from its start until it is done or fails.
- **FR-009 Temporary**: The cue MUST go away with the first words of the answer, with a failure and
  with the end of the conversation. It MUST NOT stay as a row, be stored, reach an agent or be logged.
- **FR-010 Look**: The cue MUST be readable in light and dark, take one line and not rely on color
  alone. With reduced motion, nothing in it moves.
- **FR-011 Screen reader**: "Checking" MUST be announced once per message, politely. Names, tools and
  seconds MUST NOT be announced.
- **FR-012 Other clients**: A client that ignores the cues MUST get the same answers as before. A
  client MUST be able to ask for a signal when a tool starts and when it ends. Without asking, it gets
  no new kind of message.
- **FR-013 Voice unchanged**: Voice calls and voice tests MUST behave as before. Voice and text MUST
  keep using the same agents.
- **FR-014 Documentation**: The maintained documentation MUST describe what someone sees in a text
  conversation, in Test Lab and in other clients, and the order of deployment if one matters.

### Key Entities

- **Cue**: What is going on in the turn now: an agent works, an agent took over, or a tool runs. It
  exists only while an answer is awaited.

### Visual design

Visual decision: one temporary line at the end of the conversation, where the answer will appear. It
reads from left to right: three dots that move calmly, then the handover from one agent to the next, or
the agent and its tool while one runs, then the seconds. The answer takes its place.

```text
  You       Can you check order 4711 for me?

  ● ● ●                                      right after sending
  ● ● ●  Routing → Orders                    after a handover, before the answer
  ● ● ●  Orders · Order lookup  4 s          while a tool runs
```

The handover reads like the one in the finished turn. Not chosen: rows that stay (each
finished turn already shows its handovers and tools) and a cue in the page header (far from where
the reader looks).

Diagram decision: required. A small state diagram shows what starts, changes and ends the cue.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In automated tests of text turns between agents without tools, the number of requests
  to the model is always the number of handovers plus one. The automatic move from Welcome to Routing
  after the greeting needs no request and doesn't count.
- **SC-002**: In an automated test with a slow tool, the cue shows the tool until it is done, and in
  a second one until it fails.
- **SC-003**: One browser test goes through sending, handover, tool, answer and failure and finds the
  right cue each time, with the dots right after sending and the handover before the answer. No row of
  a cue is left in the conversation.
- **SC-004**: After the deployment to `int`, the two conversations of the issue are repeated with the
  same agents. The three turns with a handover take less than 5.9, 5.3 and 9.3 seconds, and no
  request is made only for a status line.
- **SC-005**: Automated tests show that a version whose stored texts ask for reports still loads,
  can be published and answers in text and voice.
- **SC-006**: The existing voice tests pass unchanged.

## Assumptions

- Where nothing else is said, the cue follows the voice status of #585: it appears at once, shows
  whole seconds after 3 seconds, and its dots move for less than 5 seconds.
- The cue also shows while the first greeting is awaited. What Welcome says is out of scope.
- The new cue is for the conversation in Test Lab. The previous test page gets nothing new. The
  comparison of a replay keeps its own words "Waiting for the answer…".
- The chips and the trace of a finished turn stay as they are. They keep the record of handovers
  and tools.
- People repeat the two conversations of SC-004 after the merge, because the change must be in `int`
  first.
- Out of scope: voice (#582, #585), the fast text model (#605) and the first words of Welcome.

Acceptance scenarios: User Stories 1 to 3 above are the scenarios for the changed intent.
