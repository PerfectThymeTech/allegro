# Feature Specification: Console v2 · Turn timing telemetry

**Feature Branch**: `copilot/feature-console-v2-timing-telemetry`

**Created**: 2026-12-26

**Issue**: #125

**Status**: Draft

**Input**: User description: "Issue #125: [Feature]: Console v2 · Turn timing telemetry"

## Context

Test Lab should show where the time of a turn went. The runtime measures only
a few timings today, writes them to its log and sends none to the console.
Nothing measures how long a caller waits between the end of their sentence and
the first word of the answer.

This feature makes the runtime time every text and voice turn and send the
result to the console. It has no user interface: #141 draws the values, and
#350 stores them for charts and lists. It is part of Console v2 (#176) and
builds on the conversation records of #118.

## Scope record

```sdd-scope
{"repair": false,
 "expected": "A client that asks for timing gets one content-free timing event per finished turn, the console passes valid events on to the browser, and the runtime logs one content-free entry per turn. Clients that do not ask see no change.",
 "source": null,
 "impact": {
   "internalOnly": {"value": "no", "fact": "Clients of both conversation endpoints can receive a new event."},
   "intentChanged": {"value": "yes", "fact": "Timing every turn and sending it to the console is new behavior."},
   "interaction": {"value": "no", "fact": "The feature adds no screens and no visible text. #141 draws the values."},
   "interface": {"value": "yes", "fact": "Both conversation endpoints gain a way to ask for timing and a turn.timing event, and the console passes one new message type to the browser."},
   "data": {"value": "no", "fact": "Timing is held in memory for the running turn only. #350 covers storing it."},
   "access": {"value": "no", "fact": "Endpoints, sign-in and permissions stay the same."},
   "security": {"value": "yes", "fact": "The console must validate and bound an additional event that comes from the runtime."},
   "privacy": {"value": "yes", "fact": "The event and the log entry describe a conversation, so neither may carry any of its content."},
   "breaking": {"value": "no", "fact": "Timing is sent only on request, so existing clients keep working."},
   "destructive": {"value": "no", "fact": "No stored data is changed or removed."},
   "irreversible": {"value": "no", "fact": "Nothing is stored, so the feature can be removed without a migration."}}}
```

## Clarifications

### Session 2026-12-26

Copilot decided the answers to Q1 to Q5 and the two notes below under
@marvinbuss's [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted them [from his account](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8088887632).
They aren't his personal decisions. Presentation: P125-C1 at `4af5ca0b`.

- Q1: Should the documentation have three sequence diagrams, one for each kind of turn? → A: Yes, three small ones. Text below them explains interrupted and estimated turns (FR-016).
- Q2: Which moment ends "end of turn" and begins "speech starts" in a voice turn answered without the agents? → A: The runtime receives the first audible audio of the answer from the voice service (FR-005).
- Q3: When is a voice turn final as answered without the agents? → A: When the caller speaks again or the test ends (FR-005).
- Q4: Do the greeting and the goodbye count as turns? → A: No. Neither gets an event or a log entry (FR-001, FR-002, FR-014).
- Q5: What happens when a turn fails, runs out of time or loses its client before the answer? → A: No event, but a log entry with the result "failed" and the durations so far (FR-002, FR-014).
- Note on asking for timing: The console asks only in Console v2, because only #141 shows the values. Today's console sends and receives exactly what it does now, so the event stays off until v2 is switched on (FR-013, SC-006).
- Note on SC-003: A short measurement of the added work in the existing test setup is enough. No new load test and no repeated capacity rounds.
- Q6: Does a voice event show the agents and tool calls with their times too? → Yes, inside the "agents" phase. The three main phases still add up. #141 shows tool times for both kinds of turn (FR-004) (agent decision Q6).
- Q7: How does the event show that a tool call failed? → Each tool call says whether it completed or failed, without the reason. #141 names failed calls and gets them only from this event (FR-009) (agent decision Q7).
- Q8: From when does an undelegated turn count if the end of the caller's sentence isn't known? → From the moment the caller's last words reached the runtime, marked `estimated`. There is no delegation to count from (FR-007) (agent decision Q8).
- Q9: Is the voice request to clarify an unclear question an answer? → Yes. The turn completes with no agents and no steps. The spoken line after a failure isn't an answer, so that turn stays failed (FR-008) (agent decision Q9).
- Q10: How does the runtime work out when the caller stopped speaking? → A: From the voice service's own timeline, placed on the runtime's clock by the message that arrived with the least delay. **This replaces the formula in the issue** (first audio frame plus the end of the transcript), which would be late by the drift between the two clocks. A wait is never negative: it is then zero and the turn is marked `estimated` (FR-004, FR-005, FR-007). Copilot [decided this](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8089402622) under the same standing instruction, not @marvinbuss personally. Presentation: P125-A3 at `33a0d197`.
- Note on Q10: This pull request adds no measurement on real turns. Checking the assumption in `int` belongs to #299, before v2 is switched on.
- Q15: Which turn do caller words belong to that arrive only after an answer without the agents has started? → The turn in which they were spoken. Only words that begin after the answer started count as the caller speaking again (FR-005) (agent decision Q15).

Diagram decision: required

## User Scenarios & Testing *(mandatory)*

Acceptance scenarios: the numbered cases under the three user stories cover text turns, voice turns, limits, compatibility and invalid events.

### User Story 1 - See why a text answer was slow (Priority: P1)

As an editor testing in Test Lab, I want the time of each text turn split into
its phases, so I see whether an agent or a tool made the answer slow.

**Why this priority**: It is the core outcome and works without speech.

**Independent Test**: Run a text turn that hands over between two agents and
calls a tool, asking for timing. Compare the event with the known delays of
the test agents and the tool.

**Acceptance Scenarios**:

1. **Given** the client asked for timing, **When** a text turn completes,
   **Then** the runtime sends one `turn.timing` event after the last
   `text.delta` and before `text.completed`.
2. **Given** that event, **Then** it holds these phases in order, each with
   start and duration in milliseconds: message received, delegated to agents,
   one per agent that ran with its tool calls inside, and reply streamed.
3. **Given** the client didn't ask for timing, **When** a turn completes,
   **Then** it gets no such event and everything else is unchanged.
4. **Given** the console receives a timing event it can't validate, **Then**
   it drops and logs the event, and the conversation goes on.
5. **Given** the console runs without Console v2, **When** a tester runs a
   text or voice test, **Then** it doesn't ask for timing, and its messages
   are the same as today.

---

### User Story 2 - See how long a caller waited (Priority: P1)

As an editor testing by voice, I want the time from the end of my sentence to
the first audio of the answer, so I see whether speech or the agents caused a
pause.

**Why this priority**: Nothing measures this wait today, and it is what
callers notice.

**Independent Test**: Run voice turns against a simulated voice service with
known delays: delegated, not delegated, interrupted, and with an unknown end
of sentence.

**Acceptance Scenarios**:

1. **Given** a voice turn that was delegated to the agents, **When** its
   answer starts, **Then** the event holds "end of turn", "agents" and "speech
   starts", and their sum is the time from caller stops to first audio.
2. **Given** a voice turn answered without the agents, **Then** the event
   holds "end of turn" and "speech starts" and says it wasn't delegated. The
   event comes when the caller speaks again or the test ends.
3. **Given** the caller speaks again before the answer starts, **Then** the
   turn is marked `interrupted` and has no time to first audio.
4. **Given** the end of the caller's sentence isn't known, **Then** the time
   counts from the delegation and the turn is marked `estimated`.
5. **Given** a filler phrase or wait remark plays before the answer, **Then**
   it doesn't count as the first audio.

---

### User Story 3 - Notice a turn that is close to failing (Priority: P2)

As an editor, I want to see how much of its time and step limit a turn used
and which handovers it made, so I notice a turn that nearly failed.

**Why this priority**: It explains risk, but only adds to the timing above.

**Independent Test**: Run a turn with one applied and one refused handover,
and compare the event with the configured limits.

**Acceptance Scenarios**:

1. **Given** any turn with an event, **Then** the event holds the agents in
   order, the handovers with their result, the time used and allowed, and the
   model steps used and allowed.
2. **Given** a handover was refused, **Then** the event shows it with its
   refusal result, and the agent that kept the turn stays in order.
3. **Given** an operator changed the time limit for voice turns, **Then** the
   event shows the changed limit.

### Edge Cases

- **Many tool calls**: the event stays within its size limit. It drops
  detail, not the turn itself (see Assumptions).
- **Several delegations**: a new delegation before the answer to the previous
  one starts ends the previous turn as `interrupted`.
- **A remark before a delegation**: speech that the voice service adds by
  itself before it delegates isn't the answer to an undelegated turn.
- **Late words**: the voice service can report the caller's words after the
  delegation or the answer. They belong to the turn in which they were spoken.
  If that puts the end of the sentence after the delegation or the answer, the
  wait is zero and the turn is marked `estimated`.
- **Undelegated turn**: it has no agents, handovers or model steps, so those
  lists are empty and the used values are zero.
- **Greeting and goodbye**: they aren't turns, so they get no event and no log
  entry.
- **Failed turns**: a turn that fails, runs out of time or loses its client
  before the answer gets no event, only a log entry with the result "failed".
- **New console, older runtime**: the older runtime refuses the request for
  timing, so the test doesn't start. The runtime must be updated first.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The runtime MUST time every text and voice turn, whether or not
  the client asked for timing. The greeting and the goodbye aren't turns.
- **FR-002**: For a client that asked, the runtime MUST send exactly one
  `turn.timing` event for each completed text turn, after the last
  `text.delta` and before `text.completed`. A failed turn MUST NOT get an
  event.
- **FR-003**: The event of a text turn MUST hold the phases message received,
  delegated to agents, one per agent that ran with its tool calls inside, and
  reply streamed, in this order, each with start and duration in
  milliseconds. Its reply time MUST run from the request to `text.completed`.
- **FR-004**: The event of a delegated voice turn MUST hold "end of turn",
  "agents" and "speech starts", which add up to the time from caller stops to
  first audio. The agents that ran and their tool calls MUST be inside
  "agents", each with start and duration.
- **FR-005**: The event of an undelegated voice turn MUST hold "end of turn"
  and "speech starts" and say that the turn wasn't delegated. "End of turn"
  MUST end when the runtime receives the first audible audio of the answer
  from the voice service. The event MUST be sent when the caller speaks again
  or the test ends. Late words of the same sentence MUST NOT count as
  speaking again. At most one event MUST be sent per voice turn.
- **FR-006**: A turn whose answer hadn't started when the caller spoke again
  MUST be marked `interrupted` and MUST NOT have a time to first audio.
- **FR-007**: If the end of the caller's sentence isn't known, the time MUST
  count from the delegation and be marked `estimated`. An undelegated turn
  MUST then count from the moment the caller's last words reached the runtime.
  A wait MUST NOT be negative. If the caller seems to stop after the phase
  ended, "end of turn" MUST be zero and the turn MUST be marked `estimated`.
- **FR-008**: A filler phrase, a wait remark or the spoken line after a failure
  MUST NOT count as the first audio of the answer. A request to clarify an
  unclear question counts as an answer.
- **FR-009**: The event MUST hold the agents in order, the handovers with
  their result, the time used and allowed, and the model steps used and
  allowed. Each tool call MUST say whether it completed or failed. Allowed
  values MUST be the limits in force for that turn.
- **FR-010**: The event MUST name agents and tools only by id and MUST NOT
  hold what was said, prompts, tool arguments or tool results.
- **FR-011**: The event MUST have at most 32 phases and 4 KiB.
- **FR-012**: A client that didn't ask for timing MUST NOT get the event, and
  its other messages MUST stay unchanged. Asking for timing MUST be possible
  on both endpoints.
- **FR-013**: The console MUST ask for timing only while Console v2 is
  switched on. It MUST then pass valid events on to the browser, and drop and
  log an event it can't validate without ending the conversation. The log
  entry MUST NOT hold the rejected values. Without Console v2, the console
  MUST send and receive exactly what it does today.
- **FR-014**: When a turn ends, the runtime MUST log one `test.turn` event with
  the mode, whether the turn was delegated, the result and the durations,
  without content. A failed turn MUST be logged with the result "failed" and
  the durations so far.
- **FR-015**: Measuring MUST use a clock that can't jump and values in memory,
  and MUST NOT read or write storage or the network on the audio or streaming
  path.
- **FR-016**: The documentation MUST describe the event with three sequence
  diagrams, one each for a text turn, a delegated voice turn and an
  undelegated voice turn, and explain interrupted and estimated turns in text
  below them. It MUST say that an undelegated turn before the first delegation
  can show too short a wait. It MUST describe the log event, say that the
  runtime is updated before a console that asks for timing, and correct the
  outdated ten-second budget.

### Key Entities

- **Turn timing**: the result for one turn: mode, delegated or not,
  interrupted, estimated, phases, agents, handovers, and used and allowed time
  and model steps.
- **Phase**: a named part of a turn with start and duration. An agent phase
  contains the tool calls of that agent.
- **Caller stops**: the end of the caller's last words before the delegation
  or, without one, before the answer. The voice service reports it on its own
  timeline. The message that arrived with the least delay places that timeline
  on the runtime's clock.
- **First audio**: the first audible audio of the answer that the runtime
  sends after the answer was handed to the voice service.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In tests with known delays, every reported phase is within 50 ms
  of the delay that was set.
- **SC-002**: For every delegated voice turn with an answer, the phases add up
  to the time from caller stops to first audio, within 3 ms of rounding.
- **SC-003**: Timing adds at most 3 ms per turn and 0.1 ms per audio frame at
  the 95th percentile, checked with a short measurement of the added work in
  the existing test setup of #118.
- **SC-004**: In the privacy test, no timing event or log entry contains any
  of the planted caller words, prompts, tool arguments or tool results.
- **SC-005**: Clients that don't ask for timing receive the same messages as
  before in the existing endpoint tests.
- **SC-006**: Tests show that no text or voice test asks for timing while
  Console v2 is off, in every environment configuration.

## Assumptions

- A turn that exceeds 32 phases or 4 KiB keeps its totals and agents, drops
  the latest tool calls first, and says that detail is missing.
- The limit of #118 applies to the time that turn timing itself adds,
  measured in the same way.
- The caller's end of sentence comes from the transcript, so it is as exact as
  the voice service reports it.
- The voice service reports a delegation soon after the moment it refers to.
  #299 checks this in `int`. Until the first delegation of a test, only the
  later transcripts place the timeline, so a wait can look too short.
- Caller speech that gets neither an answer nor a delegation isn't a turn of its
  own. What the caller says next continues the same turn.
- The plan picks how a client asks for timing on each endpoint. The signed
  start permit stays unchanged.

## Out of Scope

- Every screen (#141).
- Storing the values, and percentiles (#350).
- A latency target (#149).
- Time spent in the browser.
- Measuring real turns in `int` (#299).
