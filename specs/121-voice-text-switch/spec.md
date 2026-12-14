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
shared history, admission and permits per leg, defined failure behaviour,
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
  session"): the voice leg's shared history (transcripts and work entries) is
  now saved into the conversation as described in FR-007 and FR-022. Voice
  audio is still never recorded or stored by this feature.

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
   conversation order.
3. **Given** a voice leg ended by its idle or time limit with a goodbye,
   **When** a later text leg names the conversation id, **Then** the goodbye
   is part of the history and the conversation continues, within the limits of
   FR-018.

---

### User Story 2 - Type, then talk in the same conversation (Priority: P1)

A tester types first, then switches to voice. The voice assistant continues
without greeting and without asking again for information already given in
text, and the agent that was answering in text keeps working.

**Why this priority**: The switch has to work in both directions for the
design's single conversation; Test Lab and simulated callers need both.

**Independent Test**: Through the public endpoints, run two text turns that
hand over to an entry agent, then open a voice leg with the conversation id.
Check that `ready` carries the id, that no greeting is spoken, that the
delegation scope is that of the active agent's reachable communities, and
that a delegated request is answered by the same agent with the text history.

**Acceptance Scenarios**:

1. **Given** a text conversation, **When** a voice leg starts with its
   conversation id, **Then** the runtime loads the stored history, keeps the
   active agent and pending destination, sends no greeting, and gives the
   speaking model the delegation scope of the active agent's reachable
   communities.
2. **Given** the voice leg of scenario 1, **When** the caller refers to
   something said in text, **Then** the voice assistant doesn't ask again for
   it, as defined by FR-010, and the delegated work sees the whole history.
3. **Given** a conversation, **When** it goes voice → text → voice, **Then**
   every leg continues the same conversation, and the third leg's agent sees
   the entries of both earlier legs in order.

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
   history, and the console says "The last spoken part of the call couldn't be
   kept."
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

---

### User Story 6 - Today's Test page keeps the conversation on a mode change (Priority: P2)

Until Test Lab (#132) replaces it, a tester on today's Test page changes
**Mode** during a conversation, and the conversation continues in the other
mode instead of being cleared.

**Why this priority**: It makes the capability usable and testable in the
console before Test Lab exists, and it is the interim surface of this
feature.

**Independent Test**: In the Test page browser suite, start a voice test,
change **Mode** to text, type a message; then change **Mode** back to voice.
Check that the log is kept, the status rows appear, and the conversation id is
the same in every leg.

**Acceptance Scenarios**:

1. **Given** a conversation on the Test page, **When** the tester changes
   **Mode**, **Then** the log is kept and a status row "Switched to text ·
   same conversation, same agent" (or "Switched to voice · same conversation,
   same agent") appears before the first turn in the new mode.
2. **Given** a switch that is refused or fails, **When** the Test page shows
   it, **Then** it uses the alert row as today, with the copy of User Story 3.
3. **Given** the management relay, **When** a conversation switches, **Then**
   it keeps the conversation id across legs, signs one permit per leg, never
   stores content, and the browser engine switches legs without clearing the
   conversation.

---

### User Story 7 - Switching holds up at the slot limit (Priority: P2)

A capacity owner confirms that switching doesn't cost extra admission
refusals at the slot limit and knows how long a switch takes.

**Why this priority**: Constitution Principle VI requires measured targets for
call-handling changes before release.

**Independent Test**: Run 5 concurrent sessions at the slot limit, each
switching voice → text → voice, on `int`. Record refusals, released slots and
`switch_seconds` per direction.

**Acceptance Scenarios**:

1. **Given** 5 concurrent sessions at the slot limit, **When** each switches
   voice → text → voice, **Then** no extra admission refusal occurs and every
   slot is released.
2. **Given** the run of scenario 1, **When** it completes, **Then** the 50th
   and 90th percentiles of `switch_seconds` per direction are recorded in the
   capacity documentation against the target of SC-003.

---

### Edge Cases

- The client asks to switch to text while a delegated request is in flight:
  the work is finished or cancelled exactly as a normal stop does, and its
  result (or `[Not delivered]` part) is part of the saved history.
- The client asks to switch to text during a server-side goodbye: the goodbye
  ends the leg with its own end code; the history, goodbye included, is saved
  and a later leg may continue it (FR-018).
- The client asks to switch while the leg is not yet `ready`: refused with
  `invalid_request` and reason `not_ready`; nothing is saved.
- A publication happens between two legs: the later leg uses the revision
  pinned by the first leg (FR-019).
- The active agent of the stored history is no longer allowed by the pinned
  revision: as for text today, the conversation starts over at Welcome, which
  hands over to Routing, with every entry kept.
- The history reaches the 256 KiB context limit, 192 KiB or 2,048 entries
  across legs: condensing and the limits apply across legs as today (FR-013).
- The stored conversation was written before the new history version: as for
  text today, it is not read again and a new conversation starts.
- Two switch requests race (for example a double click, or two browser
  tabs): one leg wins; the other is refused with `work_busy` and changes
  nothing.
- A text turn is in flight when the tester changes **Mode** to voice: the voice
  leg waits for the text turn to end or is refused with `work_busy`; it never
  takes a second slot.
- An existing client never sends a conversation id to the voice endpoint: the
  voice endpoint behaves as today, apart from additive fields.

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
  modality.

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

**Text to voice**

- **FR-009**: A voice leg that names a conversation id MUST load the stored
  history, keep the active agent and pending destination, send no greeting,
  and give the speaking model the delegation scope of the active agent's
  reachable communities.
- **FR-010**: The speaking model MUST learn the earlier part of the
  conversation [NEEDS CLARIFICATION: as earlier turns given to it as
  untrusted conversation items, as a bounded recap, or not at all beyond the
  delegation scope (the working agents know the history)?], so that the voice
  assistant doesn't ask again for information given in an earlier leg. It
  MUST still never receive agent instructions.

**Shared history across legs**

- **FR-011**: Every history entry MUST record its modality, and the
  conversation MUST record its legs (modality, start, end and end code), so
  that entries keep conversation order across legs.
- **FR-012**: Untrusted content MUST stay labelled as today in every leg;
  caller speech and voice assistant speech from a voice leg MUST keep their
  spoken labels when read by a text agent.
- **FR-013**: The 256 KiB context limit, condensing (above 192 KiB or 2,048
  entries) and the 512 KiB document limit MUST apply across legs, as they do
  within one leg today.
- **FR-014**: The runtime MUST save a voice leg's shared history at a switch,
  at a server-side end, and after every completed exchange (proposed), so that
  a lost leg loses at most the exchange in progress. A save MUST be bounded in
  time and MUST NOT hold up the caller's audio.

**Failures**

- **FR-015**: If saving the voice history at a switch fails, the switch MUST be
  refused, the voice leg MUST keep running if it is still open, the client
  MUST get an error with reason `history_unavailable`, and the console MUST
  show "Couldn't switch to text. Keep talking, or end the session."
- **FR-016**: If a voice leg is lost (broken speaking-model connection, lost
  browser or runtime restart) before a switch, the conversation MUST continue
  from the last saved history, and the console MUST show "The last spoken part
  of the call couldn't be kept."
- **FR-017**: If a switch to voice fails at admission, the conversation MUST
  stay in text with nothing lost, and the console MUST show "Voice isn't
  available right now. Keep typing."
- **FR-018**: A voice leg ended by its idle or time limit with a goodbye MUST
  keep the goodbye in the conversation's history, and a later leg MAY continue
  the conversation. The idle timeout and the 10-minute limit MUST count
  [NEEDS CLARIFICATION: per leg, or per console session across all its legs?].
- **FR-019**: All legs of one console session MUST use the revision (or the
  Test Lab test snapshot of #142) pinned by the first leg; a publication in
  between MUST NOT change it.

**Retention and privacy**

- **FR-020**: Voice audio MUST NOT be recorded or stored by this feature.
- **FR-021**: The documentation MUST state the collection, access, retention,
  deletion and residency of the voice transcripts that a switch saves, and the
  threat model MUST cover them before release.
- **FR-022**: Voice transcripts saved into a conversation MUST be kept
  [NEEDS CLARIFICATION: with the conversation for 30 days after its last leg,
  like text, or only for the console session and deleted at its end?].
  Expiry or session end MUST be the only deletion path.

**Observability**

- **FR-023**: Every switch attempt MUST emit exactly one content-free
  `conversation.switch` event with from, to, outcome (`switched`, `refused` or
  `failed`), reason, `switch_seconds`, history size, agent role and
  correlation id. Correlation ids MUST link the legs of one conversation.
- **FR-024**: Logs, metrics, traces and error bodies MUST NOT contain
  transcripts, user text, tool payloads or prompts.
- **FR-025**: The switch events MUST carry the fields that conversation
  records (#118) need: a timeline event "Caller switched to text" or "Caller
  switched to voice" with its offset, the modalities used (for a channels
  list with both), and a flag for "switched mid-call" live counts.

**Contracts and console**

- **FR-026**: The switch MUST work through the public text and voice endpoints
  with additive, versioned fields (an optional conversation id when a voice leg
  starts, the conversation id in `ready` and `ended`, a switch reason for
  stopping, the end code `switched`), documented in the conversation endpoint
  documentation. A voice client that never sends a conversation id MUST behave
  as today.
- **FR-027**: The management relay MUST keep the conversation id across legs,
  sign one permit per leg and never store content; the browser engine MUST
  switch legs without clearing the conversation.
- **FR-028**: On today's Test page, changing **Mode** during a conversation
  MUST continue the conversation in the other mode, keep the log and add the
  status row "Switched to text · same conversation, same agent" or "Switched
  to voice · same conversation, same agent". Refusals and failures MUST use the
  alert row with the copy of FR-015 to FR-017.

**Verification and documentation**

- **FR-029**: Automated tests MUST cover voice → text, text → voice,
  voice → text → voice, refused and failed switches, and the ownership checks;
  one acceptance run on `int` MUST pass.
- **FR-030**: The documentation MUST be updated with Mermaid sequences for
  voice → text and text → voice: conversation endpoints, text history
  runbook, security (stored text conversation history and shared conversation
  history), capacity, architecture, monitoring runbook and management
  frontend (interim mode change). Any store or expiry change MUST be made in
  Terraform.

### Key Entities *(include if feature involves data)*

- **Conversation**: one id, one owner (the manager identity), a pinned
  revision, the shared history, the active agent and community, a pending
  Routing destination and its list of legs. Its voice transcripts are kept as decided in FR-022.
- **Leg**: one voice session or one text turn of a conversation, with its
  modality, start, end and end code (`switched`, `stopped`, `inactivity`,
  `time_limit`, `ended_by_server` or an error). Takes one admission slot and
  one start permit. At most 20 per conversation.
- **Shared history entry**: the typed entries of feature 007 (user text,
  caller speech, voice assistant speech, agent answer, delegation result,
  tool call and result, handover, progress, condensed account), each with its
  modality and in conversation order across legs.
- **Switch event**: a content-free record of one switch attempt: from, to,
  outcome, reason, `switch_seconds`, history size, agent role, correlation id
  and offset from the conversation start.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 100% of the automated acceptance runs, an agent after a
  switch sees every entry of the earlier legs in conversation order, and no
  greeting or agent change is sent on a switch.
- **SC-002**: With 5 concurrent sessions at the slot limit, each switching
  voice → text → voice, no extra admission refusal occurs and 100% of the
  slots are released.
- **SC-003**: The 90th percentile of the voice → text switch time is at most
  2 seconds; the 50th and 90th percentiles of both directions are recorded in
  the capacity documentation.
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

## Assumptions

- **Revision pinning (proposed).** The revision (or the test snapshot of #142)
  pinned by the first leg is used by every later leg of the console session
  (FR-019); this is still to be confirmed in clarify.
- **Leg bound (proposed).** 20 legs per conversation (FR-006).
- **Copy (proposed).** The status, error and loss copy in FR-015 to FR-017 and
  FR-028 is the issue's proposed copy; "The last spoken part of the call
  couldn't be kept." is new.
- **Save after every exchange (proposed).** FR-014 saves after every
  completed exchange to limit what a lost voice leg loses; still to be
  confirmed in clarify.
- **Switch target (proposed).** At most 2 seconds at the 90th percentile for
  voice → text (SC-003). Text → voice is measured without a target.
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
- Telephony.
- Memory across separate conversations.
