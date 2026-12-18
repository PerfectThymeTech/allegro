# Feature Specification: Console v2 · Switch between voice and text in one conversation

**Feature Branch**: `copilot/feature-console-v2-switch-voice-text`

**Created**: 2026-12-14

**Issue**: #121

**Status**: Draft

**Input**: User description: "Issue #121: [Feature]: Console v2 · Switch between voice and text in one conversation"

## Context

Today a conversation is either voice or text. A voice session has one live
speech session from `ready` to `ended`, keeps its shared history only for the
session and stores nothing ("Voice sessions store nothing; audio, transcripts
and provider bodies stay volatile", `docs/conversation-endpoints.md`, Voice
endpoint). A text conversation is stored per owner for 30 days after its last
turn (`docs/runbooks/text-history.md`).

The Allegro Console v2 design (parent issue #176) is built on one conversation
in both channels: Test Lab says "Talk or type in one conversation" and shows
"Switched to text · same conversation, same agent"; a simulated caller follows
"Voice, then text"; Overview counts "3 switched mid-call"; a conversation
timeline shows "+0:41 Caller switched to text". This feature adds that
capability to the conversation runtime and to the management console's relay:
one conversation id across modalities, **legs** that switch from voice to text
and back with the same active agent, the voice leg's history carried into the
shared history, a short recap for the voice assistant when a conversation
continues in voice, admission and permits per leg, defined failure behaviour,
content-free switch events, capacity measurements, threat model and docs.

It blocks #132 (Test Lab conversation), #156 (Simulated callers: try one
call), #147 (Overview: Live now), #133 (Conversations list) and #143
(Conversation detail timeline), and coordinates with #118 (Conversation
records): whichever merges second writes switch events into records.

### Supersedes parts of feature 007

This specification explicitly supersedes two points of
`specs/007-shared-conversation-history/spec.md`; that directory is not edited:

- **Assumptions, Modality** and **Out of Scope** ("Each conversation stays in
  one modality. Switching between voice and text inside one conversation …
  [is] out of scope"): a conversation may now switch between voice and text.
  Memory across separate conversations stays out of scope.
- **Assumptions, Voice is volatile** ("voice history lives only for the
  session"): every voice leg's shared history (transcripts and work entries)
  is now saved into the conversation after every completed exchange, at a
  switch and at a server-side end (FR-007, FR-014), and kept for 30 days after
  the conversation's last leg (FR-022). This includes a voice call that never
  switches. Voice audio is still never recorded or stored by this feature.

## Clarifications

### Session 2026-12-14

- Q: Should today's Test page show a switch as the issue describes, and should the docs draw the two switches as sequence diagrams like the issue's? → A: Yes (A). The existing **Mode** selector switches the conversation and keeps the log, the conversation and the agent. One status row "Switched to text · same conversation, same agent" (or the voice equivalent) appears before the first turn in the new mode. A failed switch shows an alert and keeps the current mode. **Stop** still clears the conversation. Both directions are documented with sequence diagrams. (@marvinbuss, PR comment 7717855826)
- Q: How long should the voice transcripts that a switch saves into a conversation be kept? → A: With the conversation for 30 days after its last leg, deleted on expiry (A). This is transcript history, not raw voice audio storage. (@marvinbuss, PR comment 7717855826)
- Q: When a conversation switches to voice, how should the speaking model (GPT-Live) learn what was said in the earlier legs, so that it doesn't ask again? → A: A text model writes a short, bounded recap of the earlier history when switching to voice (B). The recap is passed to GPT-Live as untrusted conversation content, never as instructions. The spec accounts for the extra call's latency, privacy and failure behaviour, and flags unresolved decisions instead of silently choosing a different option. (@marvinbuss, PR comment 7717855826)
- Q: Should a voice leg's history be saved only when it switches (and at a server-side end), or also after every completed exchange? → A: After every completed exchange, at a switch and at a server-side end, off the audio path (A). (@marvinbuss, PR comment 7717855826)
- Q: Should the voice idle timeout and the 10-minute call limit count per voice leg, or across all legs of the console session? → A: Per voice leg: each voice leg has its own idle timeout and 10-minute limit, text gets no new limit, and the 20-leg bound and the sign-in expiry stay (A). (@marvinbuss, PR comment 7717855826)

### Session 2026-12-15

- Q: Which parts of the earlier conversation may the text model use to write the recap for the speaking model? → A: Only the caller-visible dialogue of all earlier voice and text legs (A). Tool calls and results, internal handovers and prompts are excluded. The recap reaches GPT-Live as untrusted conversation content, never as instructions, and is never stored, logged or emitted. If GPT-Live can't accept it as conversation content, the decision returns to the maintainer. (@marvinbuss, PR comment 7719184167)
- Q: If the recap isn't written in time or the text model fails, should the voice leg start without it, or should the switch to voice be refused? → A: The voice leg starts without it, with the delegation scope only (B). The outcome is recorded, never the recap. For a normal same-agent switch without a recap, the console shows "Switched to voice · same conversation, same agent · earlier details may be asked again". (@marvinbuss, PR comment 7719184167)
- Q: What size and time limits should the recap have, and what 90th-percentile switch times should each direction meet? → A: The recap has at most 1,000 characters and is written within 4 seconds (A). At the 90th percentile, voice → text takes at most 2 seconds and text → voice at most 6 seconds from the leg request to `ready`, recap time included. (@marvinbuss, PR comment 7719184167)
- Q: When a revision is published between two legs of a conversation, should the later leg use the newly active revision, or keep the revision the first leg used? → A: Each leg uses the revision active when it starts and records it (A). If the previous agent is no longer allowed, the conversation restarts at Welcome with the history intact. Pinning test snapshots is left to #142. (@marvinbuss, PR comment 7719184167)
- Q: After a voice leg on today's Test page ends on its own (idle or time limit, with a goodbye), can the tester continue the same conversation there, or does the test end as today? → A: The test ends as today (B): after an automatic voice goodbye (idle or time limit), the log stays until **Start** begins a new conversation. Continuing through the endpoints stays supported. Conversation records (#118) must tell a voice leg's end apart from a terminal conversation goodbye. (@marvinbuss, PR comment 7719184167)
- Q: When a later leg continues a conversation whose voice leg ended with an automatic goodbye (idle, time limit or another server-side end), which agent should it continue with? → A: The agent, community and pending Routing destination from just before the automatic goodbye (A). The handover to Goodbye and the goodbye's transcript stay in the history but aren't saved as the position. If that agent is no longer allowed, the active-revision rule of round 2 applies. The automatic goodbye still ends the test on today's Test page. (@marvinbuss, PR comment 7727891474)
- Q: Which status row should today's Test page show for a switch whose revision no longer allows the agent, so that the conversation starts over at Welcome and Routing takes over? → A: "Switched to text · same conversation, new agent" or "Switched to voice · same conversation, new agent", with " · earlier details may be asked again" added for a voice leg without a recap (A). (@marvinbuss, PR comment 7727891474)
- Q: After a voice leg on today's Test page is lost (broken GPT-Live connection or runtime restart), can the tester continue the same conversation there, or does the test end as today? → A: The tester can continue (A). If the voice connection is lost or the runtime restarts while the Test page is open, the page keeps the log and the conversation and shows "The last spoken part of the call couldn't be kept." in the alert row. Changing **Mode** to text continues from the last saved history; **Start** begins a new conversation. This is distinct from an automatic goodbye, which ends the test. (@marvinbuss, PR comment 7727891474)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Talk, then type in the same conversation (Priority: P1)

A tester talks to the voice assistant, then switches to text and types a
question. The same agent answers with everything said so far: the caller's
and the voice assistant's spoken words, the results the agents gave, tool
calls, handovers and progress.

**Why this priority**: This is the core promise of the Console v2 design
("Talk or type in one conversation") and the switch direction the simulated
caller "Voice, then text" depends on.

**Independent Test**: Through the public endpoints, open a voice leg, have one
delegated exchange that hands over to an entry agent, ask to switch to text,
then send a text turn with the returned conversation id. Check the ended code,
that the same agent answers without a greeting or agent change, and that the
agent's input contains every entry of the voice leg.

**Acceptance Scenarios**:

1. **Given** an open voice leg, **When** the client asks to switch to text,
   **Then** the runtime stops taking caller audio, finishes or cancels work in
   flight as a normal stop does, saves the voice leg's shared history into the
   conversation, and ends the leg normally with the end code `switched` and
   the conversation id.
2. **Given** the voice history was saved, **When** the next text turn names
   the conversation id, **Then** it continues with the same active agent,
   community and pending Routing destination, sends no greeting and no
   `agent.changed`, and the agent sees every entry of the voice leg in
   conversation order (unless the turn's revision no longer allows that
   agent, FR-019).
3. **Given** a voice leg ended by its idle or time limit with a goodbye,
   **When** a later text leg names the conversation id, **Then** the goodbye
   is part of the history and the conversation continues with the agent,
   community and pending Routing destination that were active just before
   the goodbye, without a greeting or `agent.changed`, within the limits of
   FR-018.

---

### User Story 2 - Type, then talk in the same conversation (Priority: P1)

A tester types first, then switches to voice. The voice assistant continues
without greeting and without asking again for information already given in
text, because a short recap of the conversation so far reaches it, and the
agent that was answering in text keeps working.

**Why this priority**: The switch has to work in both directions for the
design's single conversation; Test Lab and simulated callers need both.

**Independent Test**: Through the public endpoints, run two text turns that
hand over to an entry agent, then open a voice leg with the conversation id.
Check that `ready` carries the id, that no greeting is spoken, that the
delegation scope is that of the active agent's reachable communities, that
the speaking model received one recap of at most 1,000 characters, drawn
only from the caller-visible dialogue, as untrusted conversation content and
no new instructions, and that a delegated request is answered by the same
agent with the text history.

**Acceptance Scenarios**:

1. **Given** a text conversation, **When** a voice leg starts with its
   conversation id, **Then** the runtime loads the stored history, keeps the
   active agent and pending destination, sends no greeting, gives the
   speaking model the delegation scope of the active agent's reachable
   communities, and gives it a recap of the caller-visible dialogue of the
   earlier legs as untrusted conversation content (FR-010, FR-032).
2. **Given** the voice leg of scenario 1, **When** the caller refers to
   something said in text, **Then** the voice assistant doesn't ask again for
   it, as defined by FR-010, and the delegated work sees the whole history.
3. **Given** a conversation, **When** it goes voice → text → voice, **Then**
   every leg continues the same conversation, the third leg's agent sees the
   entries of both earlier legs in order, and the third leg's recap covers
   both earlier legs.
4. **Given** a text conversation, **When** the recap for a new voice leg isn't
   written within 4 seconds or the text model fails, **Then** the voice leg
   starts without a recap, with the delegation scope only, `ready` says that
   no recap was given, the switch event records the recap's outcome, and the
   stored history is unchanged (FR-033).

---

### User Story 3 - A switch that can't happen loses nothing (Priority: P1)

A tester asks to switch, but the switch is refused or fails. The conversation
stays where it was, nothing said or typed is lost, and the console says what
the tester can do next.

**Why this priority**: A switch that silently drops history or leaves a slot
occupied would break the conversation and capacity guarantees that exist
today.

**Independent Test**: In automated tests, make the history store fail during a
voice → text switch, refuse admission during a text → voice switch, lose the
voice leg before a switch, and exceed the leg limit. Check the error, the
console copy, the conversation state and the released slot in each case.

**Acceptance Scenarios**:

1. **Given** saving the voice history fails, **When** the client asks to switch
   to text, **Then** the switch is refused, the voice leg keeps running if it
   is still open, the client gets an error with reason `history_unavailable`,
   and the console shows "Couldn't switch to text. Keep talking, or end the
   session."
2. **Given** a voice leg is lost (broken speaking-model connection, lost
   browser or runtime restart) before a switch, **When** the conversation
   continues in another leg, **Then** it continues from the last saved
   history, which lacks at most the exchange in progress (FR-014), and the
   console says "The last spoken part of the call couldn't be kept."
3. **Given** a text conversation, **When** the switch to voice fails at
   admission (for example `capacity_unavailable`), **Then** the conversation
   stays in text, nothing is lost, and the console shows "Voice isn't
   available right now. Keep typing."
4. **Given** a conversation with 20 legs, **When** a further switch is
   requested, **Then** it is refused with `limit_exceeded` and the
   conversation stays in its current modality.

---

### User Story 4 - Each leg is as secure and bounded as a conversation today (Priority: P1)

A security reviewer relies on each leg being authenticated, permit-bound,
owner-checked and bounded exactly like a single-modality conversation today.
A conversation id never grants access on its own.

**Why this priority**: Constitution Principle II; persisting voice
transcripts is new stored caller data.

**Independent Test**: In automated tests, start legs with an unknown, an
expired and another manager's conversation id, with a permit of the wrong
mode, with a replayed permit, and while another leg of the same conversation
is open. Check each refusal and that the open leg is untouched.

**Acceptance Scenarios**:

1. **Given** a first leg (voice or text), **When** it starts, **Then** the
   runtime returns one conversation id, and every later leg names it.
2. **Given** a later leg, **When** its conversation id is unknown, expired or
   another manager's, **Then** it fails as `invalid_request` with reason
   `conversation_not_found`, identically in all three cases.
3. **Given** any leg, **When** it starts, **Then** it needs its own
   single-use start permit of its mode, valid for at most 30 seconds, whose
   manager identity owns the conversation.
4. **Given** an open leg, **When** another leg of the same conversation is
   requested, **Then** it is refused with `capacity_unavailable` and reason
   `work_busy`, and the open leg is untouched.
5. **Given** a switch, **When** the new leg is admitted, **Then** the
   conversation never held two admission slots at once and the manager never
   had two legs in flight.

---

### User Story 5 - Operators see how callers switch (Priority: P2)

An operator sees in monitoring and in conversation records how often callers
switch, how long a switch takes and why one failed, without seeing any
conversation content.

**Why this priority**: Constitution Principle VII; the Console v2 Live now,
Conversations list and timeline (#147, #133, #143) build on these events.

**Independent Test**: Run a voice → text → voice conversation and one refused
and one failed switch; inspect the emitted events and the conversation
record fields. Check that no content appears.

**Acceptance Scenarios**:

1. **Given** any switch attempt, **When** it ends, **Then** the runtime emits
   exactly one content-free `conversation.switch` event with from, to, outcome
   (`switched`, `refused` or `failed`), reason, `switch_seconds`, history size,
   agent role and correlation id.
2. **Given** conversation records exist (#118), **When** a conversation
   switched, **Then** each switch is a timeline event "Caller switched to
   text" or "Caller switched to voice" with its offset from the conversation
   start, and the conversation's channels list both modalities.
3. **Given** logs, metrics, traces and error bodies of any switch, **When**
   they are inspected, **Then** no transcript, user text, tool payload or
   prompt appears.
4. **Given** one voice leg that ended with an automatic goodbye (idle or time
   limit) and one conversation in which an agent handed over to Goodbye,
   **When** their events are inspected, **Then** the first is marked as a leg
   end that a later leg may continue and the second as a terminal
   conversation goodbye (FR-025).

---

### User Story 6 - Today's Test page keeps the conversation on a mode change (Priority: P2)

Until Test Lab (#132) replaces it, a tester on today's Test page changes the
existing **Mode** selector during a conversation, and the conversation
continues in the other mode with the same log, conversation and agent instead
of being cleared.

**Why this priority**: It makes the capability usable and testable in the
console before Test Lab exists, and it is the interim surface of this
feature.

**Independent Test**: In the Test page browser suite, start a voice test,
change **Mode** to text, type a message; then change **Mode** back to voice.
Check that the log is kept, the status rows appear, and the conversation id is
the same in every leg. Make one switch fail and check the alert and the kept
mode; break a voice connection and check the loss copy and that a **Mode**
change to text continues the conversation; then select **Stop** and check
that the conversation is cleared.

**Acceptance Scenarios**:

1. **Given** a conversation on the Test page, **When** the tester changes
   **Mode**, **Then** the log, the conversation and the agent shown are kept,
   and one status row "Switched to text · same conversation, same agent" (or
   "Switched to voice · same conversation, same agent") appears before the
   first turn in the new mode (scenario 7 covers a switch that starts over at
   Welcome).
2. **Given** a switch that is refused or fails, **When** the Test page shows
   it, **Then** it uses the alert row as today, with the copy of User Story 3,
   and the conversation stays in its current mode, with **Mode** showing that
   mode again.
3. **Given** a conversation on the Test page, **When** the tester selects
   **Stop**, **Then** the log and the conversation are cleared as today, and
   the next **Start** begins a new conversation; the stored history stays
   until it expires (FR-022).
4. **Given** the management relay, **When** a conversation switches, **Then**
   it keeps the conversation id across legs, signs one permit per leg, never
   stores content, and the browser engine switches legs without clearing the
   conversation.
5. **Given** a switch to voice whose leg started without a recap and kept
   the same agent, **When** the Test page shows it, **Then** the status row
   reads "Switched to voice · same conversation, same agent · earlier details
   may be asked again" (FR-033).
6. **Given** a voice leg that ended on its own with an automatic goodbye
   (idle or time limit), **When** the Test page shows the end, **Then** the
   test ends as today: the log stays visible until the next **Start**, which
   begins a new conversation, and changing **Mode** doesn't continue it.
7. **Given** a switch whose revision no longer allows the agent, so that the
   conversation starts over at Welcome (FR-019), **When** the Test page shows
   it, **Then** the status row reads "Switched to text · same conversation,
   new agent" or "Switched to voice · same conversation, new agent" (with
   " · earlier details may be asked again" for a voice leg without a recap),
   and the agent shown changes.
8. **Given** a voice leg on the Test page is lost (the voice connection
   broke or the runtime restarted), **When** the page shows the loss,
   **Then** it keeps the log and the conversation and shows "The last spoken
   part of the call couldn't be kept." in the alert row; changing **Mode** to
   text continues the conversation from the last saved history, and
   **Start** begins a new conversation.

---

### User Story 7 - Switching holds up at the slot limit (Priority: P2)

A capacity owner confirms that switching doesn't cost extra admission
refusals at the slot limit and knows how long a switch takes.

**Why this priority**: Constitution Principle VI requires measured targets for
call-handling changes before release.

**Independent Test**: Run 5 concurrent sessions at the slot limit, each
switching voice → text → voice, on `int`. Record refusals, released slots,
`switch_seconds` per direction and the recap's duration.

**Acceptance Scenarios**:

1. **Given** 5 concurrent sessions at the slot limit, **When** each switches
   voice → text → voice, **Then** no extra admission refusal occurs and every
   slot is released.
2. **Given** the run of scenario 1, **When** it completes, **Then** the 50th
   and 90th percentiles of `switch_seconds` per direction are recorded in the
   capacity documentation against the targets of SC-003 (voice → text at
   most 2 seconds, text → voice at most 6 seconds).

---

### Edge Cases

- The client asks to switch to text while a delegated request is in flight:
  the work is finished or cancelled exactly as a normal stop does, and its
  result (or `[Not delivered]` part) is part of the saved history.
- The client asks to switch to text during a server-side goodbye: the goodbye
  ends the leg with its own end code; the history, goodbye included, is saved
  and a later leg may continue it with the agent that was active before the
  goodbye (FR-018).
- The client asks to switch while the leg is not yet `ready`: refused with
  `invalid_request` and reason `not_ready`; nothing is saved.
- A publication happens between two legs: the later leg uses the revision
  active when it starts and records it with the leg (FR-019).
- The active agent of the stored history is no longer allowed by the later
  leg's revision: as for text today, the conversation starts over at Welcome,
  which hands over to Routing without a new greeting, with every entry kept;
  the client gets the `agent.changed` of that handover (FR-019).
- The history reaches the 256 KiB context limit, 192 KiB or 2,048 entries
  across legs: condensing and the limits apply across legs as today (FR-013).
- The stored conversation was written before the new history version: as for
  text today, it is not read again and a new conversation starts.
- Two switch requests race (for example a double click, or two browser
  tabs): one leg wins; the other is refused with `work_busy` and changes
  nothing.
- A text reply is streaming when the tester wants to change **Mode** to voice:
  **Mode** is unavailable until the reply ends; a request that still races
  is refused with `work_busy` and never takes a second slot.
- The recap for a voice leg isn't ready within 4 seconds, or the text model
  fails: the voice leg starts without a recap, with the delegation scope
  only (FR-033); the stored history is unchanged and the switch event
  records the recap outcome.
- Part of the earlier caller-visible dialogue was condensed: the recap draws
  only on the caller-visible entries still kept verbatim, never on the
  condensed account (FR-032); the working agents still see the account.
- A save after a completed exchange fails during a voice leg: the leg keeps
  running, the next save writes everything since the last successful save,
  and a content-free failure event is emitted (FR-014).
- A voice leg without a conversation id starts a new conversation: it greets
  as today and gets no recap.
- A voice leg ends on its own (idle or time limit, with a goodbye) on today's
  Test page: the test ends as today and the log stays until the next
  **Start** (FR-028); a later leg through the endpoints may still continue
  the conversation (FR-018).
- A voice leg on today's Test page is lost (the voice connection broke or
  the runtime restarted, without a goodbye): the page keeps the log and the
  conversation, shows the loss copy, and a **Mode** change to text continues
  from the last saved history (FR-028).
- An agent hands over to Goodbye (a terminal conversation goodbye) and a
  later leg names the conversation id: the leg is served as a text turn
  after a goodbye is today, and the events mark the goodbye as terminal for
  conversation records (FR-025).
- An existing client never sends a conversation id to the voice endpoint: the
  voice endpoint behaves as today on the wire, apart from additive fields; its
  history is now saved (FR-014).

## Requirements *(mandatory)*

### Functional Requirements

**Conversation identity and legs**

- **FR-001**: A conversation MUST have one conversation id for all its legs.
  The first leg, voice or text, MUST return it; every later leg MUST name it.
- **FR-002**: A later leg whose conversation id is unknown, expired or owned by
  another manager MUST fail identically as `invalid_request` with reason
  `conversation_not_found`. A conversation id MUST NOT grant access on its
  own.
- **FR-003**: Each leg MUST need its own single-use start permit of its mode,
  valid for at most 30 seconds, and the permit's manager identity MUST own the
  conversation.
- **FR-004**: Each leg MUST take one admission slot, released only after
  verified cleanup. A switch MUST NOT hold two slots, and a manager MUST still
  have at most one leg in flight.
- **FR-005**: While a leg of a conversation is open, a request for another leg
  of the same conversation MUST be refused with `capacity_unavailable` and
  reason `work_busy`, and MUST NOT change the open leg.
- **FR-006**: A conversation MUST allow at most 20 legs. A further leg MUST be
  refused with `limit_exceeded` and the conversation MUST stay in its current
  modality. [NEEDS CLARIFICATION: whether the bound counts every text turn
  (text-only conversations included), each stretch between switches, or
  only voice legs (round 4, Q1)]

**Voice to text**

- **FR-007**: When the client asks a voice leg to switch, the runtime MUST stop
  taking caller audio, finish or cancel work in flight as a normal stop does,
  save the voice leg's shared history (caller and voice assistant transcripts,
  delegation results, tool calls and results, handovers and progress) into
  the conversation, and end the leg normally with the end code `switched` and
  the conversation id.
- **FR-008**: The text turn after a switch MUST continue with the same active
  agent, community and pending Routing destination, MUST send no greeting and
  no `agent.changed`, and its agent MUST see every entry of the voice leg.
  The one exception is a position that the turn's revision no longer allows
  (FR-019).

**Text to voice**

- **FR-009**: A voice leg that names a conversation id MUST load the stored
  history, keep the active agent and pending destination (unless the leg's
  revision no longer allows them, FR-019), send no greeting, and give the
  speaking model the delegation scope of the active agent's reachable
  communities. A voice leg without a conversation id MUST start a new
  conversation and greet as today, without a recap.
- **FR-010**: When a voice leg continues a conversation, a text model MUST
  write a short recap of the earlier legs, and the runtime MUST give it to the
  speaking model before the leg is `ready`, so that the voice assistant
  doesn't ask again for information given in an earlier leg. The recap MUST
  reach the speaking model as untrusted conversation content, labelled as a
  recap of the earlier conversation, never as instructions. The speaking model
  MUST still never receive agent instructions, prompts or platform rules, in
  the recap or elsewhere.
- **FR-031**: The recap MUST have at most 1,000 characters and MUST be
  written within 4 seconds. Its time MUST count toward the text → voice
  switch time and MUST fit within the voice leg's 10-second admission budget.
  At the 90th percentile, a voice → text switch MUST take at most 2 seconds,
  from the client's switch request to `ended` with `switched` (the history
  saved, so the next text turn can start), and a text → voice switch at most
  6 seconds, from the voice leg request to `ready`, recap time included
  (SC-003). The recap MUST be written with a fixed instruction shipped with
  the runtime and no tools, by the text model service the working agents
  already use, so that caller content reaches no new processor.
- **FR-032**: The recap MUST be written only from the caller-visible dialogue
  of all earlier voice and text legs: user text, caller speech, voice
  assistant speech, agent answers (greetings and goodbyes included) and
  progress updates. It MUST NOT draw on delegation results, tool calls or
  results, handovers, condensed accounts, prompts or instructions; caller
  speech and user text stay labelled as untrusted in its input. The recap
  MUST NOT be stored (it is not a history entry), logged, traced or put in an
  event or error body; only its size, duration and outcome may be. Each voice
  leg that continues a conversation MUST get a new recap.
- **FR-033**: If the recap isn't written within 4 seconds or the text model
  fails, the voice leg MUST start without a recap, with the delegation scope
  only; the working agents still have the whole history. The stored history
  MUST stay unchanged, `ready` MUST say without content that no recap was
  given (FR-026), and the switch event MUST record the recap's outcome, never
  the recap. On today's Test page, a switch that keeps the agent but got no
  recap shows the status row "Switched to voice · same conversation, same
  agent · earlier details may be asked again" (FR-028).

**Shared history across legs**

- **FR-011**: Every history entry MUST record its modality, and the
  conversation MUST record its legs (modality, revision id, start, end and
  end code), so that entries keep conversation order across legs.
- **FR-012**: Untrusted content MUST stay labelled as today in every leg;
  caller speech and voice assistant speech from a voice leg MUST keep their
  spoken labels when read by a text agent.
- **FR-013**: The 256 KiB context limit, condensing (above 192 KiB or 2,048
  entries) and the 512 KiB document limit MUST apply across legs, as they do
  within one leg today.
- **FR-014**: The runtime MUST save a voice leg's shared history after every
  completed exchange (a caller turn and the response to it, delegated work
  included, have ended), at a switch and at a server-side end, so that a lost
  leg loses at most the exchange in progress. This applies to every voice leg,
  including a voice call that never switches. A save MUST be bounded in time,
  MUST run off the audio path and MUST NOT hold up the caller's audio. A
  failed save after an exchange MUST NOT end the leg: the next save MUST write
  everything since the last successful save, and a content-free failure event
  MUST be emitted.

**Failures**

- **FR-015**: If saving the voice history at a switch fails, the switch MUST be
  refused, the voice leg MUST keep running if it is still open, the client
  MUST get an error with reason `history_unavailable`, and the console MUST
  show "Couldn't switch to text. Keep talking, or end the session."
- **FR-016**: If a voice leg is lost (broken speaking-model connection, lost
  browser or runtime restart) before a switch, the conversation MUST continue
  from the last saved history (FR-014), and the console MUST show "The last
  spoken part of the call couldn't be kept."
- **FR-017**: If a switch to voice fails at admission, the conversation MUST
  stay in text with nothing lost, and the console MUST show "Voice isn't
  available right now. Keep typing."
- **FR-018**: A voice leg ended by a server-side end with an automatic
  goodbye (`inactivity`, `time_limit` or `ended_by_server`, as defined in the
  conversation endpoint documentation) is a leg end, not the end of the
  conversation: the goodbye MUST stay in the conversation's history, and a
  later leg MAY continue the conversation through the endpoints, within the
  limits of FR-013 (today's Test page ends the test, FR-028). The later leg
  MUST continue with the agent, community and pending Routing destination
  that were active just before the automatic goodbye, with no greeting and
  no `agent.changed` (the move to Goodbye for a server-side end sends none
  today). The move to Goodbye and the goodbye's transcript MUST stay in the
  history as entries, but the move MUST NOT be saved as the conversation's
  position. If the later leg's revision no longer allows that agent, FR-019
  applies. The idle timeout and the 10-minute limit
  MUST count per voice leg, exactly as for a voice call today; text legs MUST
  get no new limit. The 20-leg bound (FR-006) and the console sign-in expiry
  MUST still cap a conversation.
- **FR-019**: Each leg MUST use the revision active when it starts, as text
  turns do today, and MUST record that revision's id with the leg (FR-011,
  FR-025). When the leg's revision no longer allows the stored position (the
  active agent and community), the conversation MUST start over at Welcome
  with every entry kept, as a text turn does today: Welcome sends no new
  greeting, hands over to Routing, and the client gets the `agent.changed` of
  that handover. In this case alone, a switch changes the agent (FR-008,
  FR-009). Pinning a Test Lab test snapshot across the legs of a console
  session is left to #142.

**Retention and privacy**

- **FR-020**: Voice audio MUST NOT be recorded or stored by this feature.
- **FR-021**: The documentation MUST state the collection, access, retention,
  deletion and residency of the saved voice transcripts, and that the recap
  sends caller content to the text model and to the speaking model; the
  threat model MUST cover both before release.
- **FR-022**: Voice transcripts saved into a conversation MUST be kept with
  the conversation for 30 days after its last leg, like text; expiry MUST be
  the only deletion path. They are transcript history (the shared history's
  entries), never voice audio.

**Observability**

- **FR-023**: Every switch attempt MUST emit exactly one content-free
  `conversation.switch` event with from, to, outcome (`switched`, `refused` or
  `failed`), reason, `switch_seconds`, history size, agent role and
  correlation id; a switch to voice MUST also carry the recap's outcome, size
  and duration. Correlation ids MUST link the legs of one conversation.
  [NEEDS CLARIFICATION: whether a leg in the other mode after a voice leg
  that ended without a switch (stopped, automatic goodbye or lost) is a
  switch, and where a voice leg after a voice leg records its recap and
  revision (round 4, Q2)]
- **FR-024**: Logs, metrics, traces and error bodies MUST NOT contain
  transcripts, user text, tool payloads or prompts.
- **FR-025**: The switch events MUST carry the fields that conversation
  records (#118) need: a timeline event "Caller switched to text" or "Caller
  switched to voice" with its offset, the modalities used (for a channels
  list with both), each leg's revision id (FR-019), and a flag for "switched
  mid-call" live counts. The events MUST also let #118 tell a leg end from a
  terminal conversation goodbye. A leg end (`switched`, `stopped`,
  `inactivity`, `time_limit`, `ended_by_server`, or a lost leg) ends only
  that leg, and a later leg continues the same conversation, as a text turn
  after an idle close does in #118. A terminal conversation goodbye is a
  handover to the Goodbye agent that an agent chose (`lifecycle`), in either
  modality; the move to Goodbye for a server-side end is not one. A later
  leg after a terminal goodbye is served as a text turn after a goodbye is
  today, and the events mark it as coming after the goodbye.

**Contracts and console**

- **FR-026**: The switch MUST work through the public text and voice endpoints
  with additive, versioned fields (an optional conversation id when a voice leg
  starts, the conversation id in `ready` and `ended`, whether a continued
  voice leg got a recap in `ready` (content-free), a switch reason for
  stopping, the end code `switched`), documented in the conversation endpoint
  documentation. A voice client that never sends a conversation id MUST behave
  as today on the wire, apart from additive fields; its history is now saved
  (FR-014).
- **FR-027**: The management relay MUST keep the conversation id across legs,
  sign one permit per leg and never store content; the browser engine MUST
  switch legs without clearing the conversation.
- **FR-028**: On today's Test page, changing the existing **Mode** selector
  during a conversation MUST continue the conversation in the other mode,
  keep the log, the conversation and the agent shown, and add one status row
  "Switched to text · same conversation, same agent" or "Switched to voice ·
  same conversation, same agent" before the first turn in the new mode. A
  switch to voice that keeps the agent but got no recap MUST show "Switched
  to voice · same conversation, same agent · earlier details may be asked
  again" instead (FR-033). A switch that starts over at Welcome (FR-019) MUST
  show "Switched to text · same conversation, new agent" or "Switched to
  voice · same conversation, new agent" instead, with " · earlier details
  may be asked again" added for a voice leg that got no recap, and the agent
  shown changes with the `agent.changed` of that handover. **Mode** MUST be
  unavailable while a text reply streams or a switch runs. Refusals and
  failures MUST use the alert row with the copy of FR-015 to FR-017 and keep
  the current mode. **Stop** MUST still clear the conversation, as today.
  After a voice leg ends on its own with an automatic goodbye (FR-018), the
  test MUST end as today: the log stays visible until the next **Start**,
  which begins a new conversation, and changing **Mode** MUST NOT continue
  it. Continuing after such an end stays available through the endpoints.
  After a voice leg on the page is lost (FR-016) because the voice
  connection broke or the runtime restarted, which skips the goodbye, the
  page MUST keep the log and the conversation and show "The last spoken part
  of the call couldn't be kept." in the alert row; changing **Mode** to text
  MUST continue the conversation from the last saved history, with the
  status row of a switch to text, and **Start** MUST begin a new
  conversation. A lost voice leg MUST NOT be shown as an automatic goodbye,
  nor an automatic goodbye as a lost leg. [NEEDS CLARIFICATION: which voice
  leg endings after `ready` the page treats as lost, and which end the test
  with their own alert as today (round 4, Q3)]

**Verification and documentation**

- **FR-029**: Automated tests MUST cover voice → text, text → voice,
  voice → text → voice, refused and failed switches, the recap's bounds,
  labelling and failure, saves after each exchange, continuing after an
  automatic goodbye and after a lost voice leg, and the ownership checks;
  one acceptance run on `int` MUST pass.
- **FR-030**: The documentation MUST be updated with two Mermaid sequence
  diagrams, voice → text and text → voice, with the participants Browser,
  Management relay, Runtime, History store and GPT-Live, and, for text →
  voice, the text model that writes the recap. The conversation endpoints,
  text history runbook, security (stored conversation history, shared
  conversation history and the recap), capacity, architecture, monitoring
  runbook and management frontend (interim mode change) documentation MUST be
  updated. Any store or expiry change MUST be made in Terraform.

### Key Entities *(include if feature involves data)*

- **Conversation**: one id, one owner (the manager identity), the shared
  history, its position (the active agent and community and a pending
  Routing destination) and its list of legs, each with the revision active
  when it started (FR-019). The move to Goodbye for an automatic goodbye is
  a history entry, never the saved position (FR-018).
  Its voice transcripts are kept with it for 30 days after its last leg
  (FR-022).
- **Leg**: one voice session or one text turn of a conversation, with its
  modality, revision id, start, end and end code (`switched`, `stopped`,
  `inactivity`, `time_limit`, `ended_by_server` or an error). Takes one
  admission slot and one start permit. At most 20 per conversation. A leg's
  end never ends the conversation; only a terminal conversation goodbye does
  so for conversation records (FR-025).
- **Shared history entry**: the typed entries of feature 007 (user text,
  caller speech, voice assistant speech, agent answer, delegation result,
  tool call and result, handover, progress, condensed account), each with its
  modality and in conversation order across legs.
- **Switch event**: a content-free record of one switch attempt: from, to,
  outcome, reason, `switch_seconds`, history size, agent role, correlation id
  and offset from the conversation start, plus the recap's outcome, size and
  duration for a switch to voice.
- **Recap**: a text of at most 1,000 characters that a text model writes
  within 4 seconds from the caller-visible dialogue of the earlier legs, for
  a voice leg that continues a conversation (FR-010, FR-031 to FR-033). It
  is untrusted conversation content for the speaking model, is written anew
  for each such voice leg, and is never stored, logged or emitted; only its
  size, duration and outcome are recorded.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 100% of the automated acceptance runs, an agent after a
  switch sees every entry of the earlier legs in conversation order, and no
  greeting or agent change is sent on a switch whose revision still allows
  the active agent (FR-019).
- **SC-002**: With 5 concurrent sessions at the slot limit, each switching
  voice → text → voice, no extra admission refusal occurs and 100% of the
  slots are released.
- **SC-003**: At the 90th percentile, a voice → text switch takes at most 2
  seconds and a text → voice switch at most 6 seconds, recap included, as
  measured in FR-031; the 50th and 90th percentiles of both directions and of
  the recap are recorded in the capacity documentation.
- **SC-004**: 100% of the switch attempts in the acceptance runs produce
  exactly one switch event, and none of the inspected logs, metrics, traces
  or error bodies contains conversation content.
- **SC-005**: 100% of the leg requests with an unknown, expired or another
  manager's conversation id, a wrong-mode or replayed permit, or while another
  leg is open are refused without changing the conversation.
- **SC-006**: In every refused or failed switch test, the conversation keeps
  every entry it had before the switch (or, for a lost voice leg, every entry
  up to the last save).
- **SC-007**: One acceptance run on `int` covering voice → text, text → voice
  and voice → text → voice passes.
- **SC-008**: In 100% of the automated text → voice acceptance runs, the
  speaking model gets the recap only as untrusted conversation content, never
  as instructions; the recap has at most 1,000 characters and contains
  nothing from tool calls or results, handovers or prompts; and no recap text
  appears in the stored history, logs, metrics, traces, events or error
  bodies.

## Assumptions

- **Leg bound.** 20 legs per conversation (FR-006), kept with the per-leg
  limits in clarify round 1.
- **Copy.** The status, error and loss copy in FR-015 to FR-017 and FR-028
  is the copy confirmed with the Test page reading in clarify round 1; the
  no-recap status row is the copy of clarify round 2, and the new-agent
  status rows and the loss alert on the Test page are the copy of clarify
  round 3.
- **Speaking model input (dependency).** Today the speaking model starts with
  an empty conversation input and gets only instructions and the delegation
  scope. The plan MUST confirm that GPT-Live accepts the recap as
  conversation content rather than instructions (FR-010). If it doesn't, the
  decision returns to the maintainer; the plan MUST NOT fall back to another
  option on its own.
- **Recap cost.** Each voice leg that continues a conversation makes one more
  text model call; the capacity documentation counts it.
- **Owner key.** Conversations stay stored under the existing owner key and
  store; the history gains a modality per entry and a list of legs.
- **One leg at a time.** A conversation has at most one open leg; switching is
  sequential, never simultaneous voice and text.
- **Interim page.** Today's Test page gets the mode-change behaviour until
  Test Lab (#132) replaces it.

## Out of Scope

- The Test Lab thread, composer and switch note (#132).
- Simulated callers' "Voice, then text" (#156).
- Live counts on Overview (#147), the conversations list (#133) and the
  conversation timeline (#143).
- Storing conversation records (#118); this feature only emits the fields
  they need.
- Recording or storing voice audio (#122).
- Pinning a revision or a Test Lab test snapshot across the legs of a
  console session (#142).
- Configuring the recap instruction in management.
- Deleting a conversation before it expires.
- Telephony.
- Memory across separate conversations.
