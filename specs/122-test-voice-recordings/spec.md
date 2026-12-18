# Feature Specification: Console v2 · Keep test voice audio for playback

**Feature Branch**: `copilot/feature-keep-test-voice-audio`

**Created**: 2026-12-15

**Issue**: #122

**Status**: Draft

**Input**: User description: "Issue #122: [Feature]: Console v2 · Keep test voice audio for playback"

## Context

No voice audio is kept today. Feature 007 states that voice audio is never
recorded or stored and that voice history lives only for the session
(`specs/007-shared-conversation-history/spec.md`, Assumptions, "Voice is
volatile"). The voice endpoint disposes audio when the session closes
(`docs/conversation-endpoints.md`, Voice endpoint), and the Test page keeps
audio only in bounded browser memory (`docs/configuration-guide.md`,
Published Browser Console).

The Allegro Console v2 design (parent issue #176) needs recorded audio of
**test** conversations: a simulated caller's **Last call** (#156), listening to
a failing simulated call from the interruption (#156, #167), the audio judges
"Turn-taking" and "Speech and tone" (#155), and saving a voice session as a
dataset case (#158).

This increment delivers test recording **off in every environment**. It
does not complete [parent #122](https://github.com/PerfectThymeTech/allegro/issues/122).
The [maintainer decision](https://github.com/PerfectThymeTech/allegro/pull/194#issuecomment-7804567314)
supersedes the original request to enable `int` here. [#267](https://github.com/PerfectThymeTech/allegro/issues/267)
owns qualification and a separate activation decision. Enabled scenarios
below use synthetic tests in this increment, not a live environment.

The capability records the voice audio of test conversations only, never
production, under documented collection, access, retention, deletion and
residency rules, and offers the consumers playback with seeking and waveform
peaks. For test sessions only, it supersedes feature 007's "Voice is volatile"
assumption; production voice stays volatile. The constitution requires these
rules and a jurisdictional recording and disclosure review before production
use (Architecture and Operational Constraints). Only non-production `int`
is eligible for future activation, so that review is not its
prerequisite; it stays required before any production recording, which this
feature does not enable.

The central voice backend is the recorder for every authorized test client.
The management application offers the controls and the playback; it never
captures audio. The playback screens belong to their consumers (#156, #167,
#158, #130). This feature delivers the backend recording and its test
recording flag (off), optional storage support, playback, peaks, deletion and
run deletion interfaces, plus the disclosure line and the per-session switch
on the Test page.

## Clarifications

### Session 2026-12-17

- Q: Should #194 turn recording on in `int`? → A: No. Keep every environment off and preserve `int` as on `main`, without a recording store binding. Defer publication, binding, qualification and activation to #267. Keep explicit opt-in before every Test page microphone start. This replaces only the rollout portion of the 2026-12-15 answer. (@marvinbuss, [PR comment 7804567314](https://github.com/PerfectThymeTech/allegro/pull/194#issuecomment-7804567314))

### Session 2026-12-15

- Q: How should the Test page show the disclosure and the "Record this session" switch? → A: In Speech mode, one 12 px `--fg-subtle` line with an info icon directly above the Start and mute controls, with the "Record this session" switch on the same row, wrapping below the line on narrow screens. During a session the switch is disabled and the line states whether this session is recorded (A). (@marvinbuss, PR comment 7733573744)
- Q: Should Test page voice sessions be recorded by default with notice and opt-out, or only on opt-in? → A: Off by default (B). The tester opts in explicitly for each session before the microphone opens; the choice doesn't carry over to the next session. Production stays out of scope. (@marvinbuss, PR comment 7733573744)
- Q: Who may play a recording and read its peaks? → A: Test page recordings: the owner only. Simulated caller and quality run recordings: the environment's testers and editors. Deletion by the owner and by deleting the owning run still apply (A). (@marvinbuss, PR comment 7733573744)
- Q: How long is a recording kept? → A: It expires 30 days after the recording starts, or earlier when the owner or the owning run deletes it (A). (@marvinbuss, PR comment 7733573744)
- Q: Playback only, or downloads too? → A: Streaming playback only; no file downloads (A). (@marvinbuss, PR comment 7733573744)
- Q: Which service controls recording, and where is it eligible? → A: The central voice backend records for every authorized test client; the management application doesn't. The flag defaults off and only makes recording available. The Test page needs explicit opt-in for each session before the microphone opens, with no carry-over. Production, telephony and customer calls remain excluded. The production jurisdictional review remains mandatory; #198 is not a dependency. The original `int` enablement decision is superseded above. (@marvinbuss, PR comment 7737169955)
- Q: Should this feature build the copy of a recording into a dataset? → A: No; #158 owns the copy (A). Only users authorized to play a recording may copy it, subject to the dataset's permissions and to #158 disclosing the dataset's different access and retention; the source recording keeps its 30-day limit. (@marvinbuss, PR comment 7737169955)
- Q: Should this feature provide an operation that deletes every recording of a run? → A: Yes (A): one audited, content-free delete-by-run operation, allowed for the run's owner, tested with synthetic run ids; #156 and #167 call it when they delete a run. No conversation deletion operation. (@marvinbuss, PR comment 7737169955)
- Q: What counts as playback starting within two seconds? → A: First rendered sample at any valid offset, including silence, and audible output at audible starts. Preserve session timing; network response alone is insufficient. (@marvinbuss, PR comment 7742596526, A1)
- Q: Can the owner delete during capture? → A: No. Return the same audited 404 as for a missing recording until capture stops and finalization finishes. Failed and incomplete recordings then qualify too. (@marvinbuss, PR comment 7742596526, I1)
- Q: How does a large run deletion finish? → A: On a drained run, persist bounded batches under one audited owner operation. Retry an empty 202 to resume; return 204 only after verified erasure. (@marvinbuss, PR comment 7742596526, U1)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A tester opts in to record a voice session (Priority: P1)

When recording is available, a tester opens the Test page in Speech mode.
Before the microphone opens, a line says what happens when they record:
the session is kept for playback,
only they can play it, and it is deleted after 30 days. A "Record this
session" switch next to it is off. The tester turns it on, starts the session,
talks to the assistant, and stops. The caller audio they sent and the
assistant audio the assistant sent are kept as two tracks aligned to the
session's clock. The next session starts with the switch off again.

**Why this priority**: Every consumer (#155, #156, #158, #167) needs a stored
recording, and a tester's voice is personal data that is kept only after the
tester's explicit choice for that session.

**Independent Test**: With recording available in a synthetic test,
start a Speech session without touching the switch and
check that nothing is stored. Turn the switch on, start a session, speak and
listen, stop, and check that a complete recording with two aligned tracks and
its metadata exists. Start the next session and check that the switch is off
again.

**Acceptance Scenarios**:

1. **Given** recording is available and the Test page is in Speech mode,
   **When** the page renders, **Then** one 12 px `--fg-subtle` line with an info icon sits
   directly above the Start and mute controls and says "Turn on Record this
   session to keep this voice session for playback. Only you can play it. It is
   deleted 30 days after recording.", and a "Record this session" switch on the
   same row is off; on narrow screens the switch wraps below the line.
2. **Given** the tester turned the switch on and the backend's test recording
   flag is on, **When** the tester starts and later stops a voice session,
   **Then** the voice backend has recorded a caller track and an assistant
   track aligned to session time, and the recording's metadata is complete.
3. **Given** the switch is off (the default), **When** the tester runs a voice
   session, **Then** nothing of its audio is stored.
4. **Given** a session is running, **When** the tester looks at the line and
   the switch, **Then** the switch is disabled and the line says "This session
   is recorded." or "This session is not recorded.".
5. **Given** a recorded session ended, **When** the tester prepares the next
   session (also after a reload or in another tab), **Then** the switch is off
   again; the choice never carries over.
6. **Given** the backend's test recording flag is off, **When** the Test page
   renders in Speech mode, **Then** neither the recording line nor the switch
   is shown, and no session is recorded.
7. **Given** "Mute input" is on for part of a session, **When** the recording
   is played, **Then** the caller track is silent for that time (nothing was
   sent); **given** "Mute output" is on, **Then** the assistant track still
   holds the assistant audio as it was sent.
8. **Given** the disclosure line and switch, **When** they are checked for
   accessibility, **Then** they meet WCAG 2.2 AA in both themes: the line's
   text contrast, the switch's name, role (`switch`) and state, and keyboard
   operation.

---

### User Story 2 - Only test sessions are recorded (Priority: P1)

A privacy reviewer and an operator can show that only test voice sessions are
ever recorded: the central voice backend records a session only when its test
recording flag is on and the session's valid test start permit asks for it,
whichever authorized test client started the session. The flag is off unless
an environment's configuration turns it on. This increment leaves it off
everywhere, including `int`.

**Why this priority**: Recording production callers without the
jurisdictional review and disclosure would breach the constitution and
callers' privacy; the guard must hold in code, configuration and tests.

**Independent Test**: Automated tests run voice sessions with every
combination of the backend flag, the permit's recording request and the
session's origin, and check that a recording exists only when the flag is on,
the request is present and the origin is a test source; configuration checks
show every environment remains off. Only the synthetic `int` fixture may
enable recording in these checks.

**Acceptance Scenarios**:

1. **Given** the backend's test recording flag is off, **When** any voice
   session runs (even with a permit that asks for recording, from any test
   client), **Then** nothing is recorded.
2. **Given** the flag is on, **When** a voice session's permit does not ask
   for recording (a test with recording off, or any non-test session),
   **Then** nothing is recorded.
3. **Given** a new environment without recording settings or an upgrade from
   the current `int` configuration, **When** the applications start, **Then**
   normal calls still work, no recording controls appear, and no recording
   resources, permissions or background activity are introduced.
   **When** an invalid configuration is proposed, **Then** it cannot replace
   the working configuration or authorize capture. **When** the unbound
   upgrade is rolled back, **Then** the prior applications work with the same
   settings and no recording data or resources need migration or deletion.
4. **Given** the flag is on and a request asks for recording, **When** it
   comes from a production, customer or telephony origin or from a non-test
   session (anything but the Test page, a simulated caller run or a quality
   run), **Then** the recording is refused: nothing is recorded, the session
   runs unrecorded, the client is told the session isn't recorded, and a
   content-free event records the refusal.
5. **Given** the same valid test permit with a recording request, **When** it
   comes from any authorized test client, **Then** the voice backend records
   it the same way; the management application never captures audio itself.

---

### User Story 3 - Testers play back a recorded test call (Priority: P1)

A tester plays back the last simulated call of a caller, or a quality reviewer
listens to a failing call starting at the interruption. The consumer screen
asks for the audio from a start offset, chooses the caller track, the
assistant track or both mixed, and seeks freely. The browser never sees a
storage address or credential.

**Why this priority**: Playback is the reason to record; #156 and #167 are
blocked on it.

**Independent Test**: Through the playback interface, request a recording's
audio for each track choice, with and without a start offset and with partial
range requests, and check the returned audio, its duration and the absence of
any storage address or credential in responses.

**Acceptance Scenarios**:

1. **Given** a finished recording the user may play, **When** they request its
   audio with a track choice of caller, assistant or both, **Then** the audio
   of that choice is streamed.
2. **Given** a start offset, **When** playback is requested, **Then** the
   audio starts at that offset on the session clock, without skipping silence.
   Both silent and audible starts meet SC-003.
3. **Given** the player asks for a byte range, **When** the request arrives,
   **Then** only that range is returned, so the player can seek.
4. **Given** any playback response, **When** it is inspected, **Then** it holds
   no storage address, shared access token or key.
5. **Given** turn timings (#125) and conversation record events (#118) of the
   same session, **When** a consumer uses their offsets to start playback,
   **Then** the audio starts at the moment those offsets name, because all use
   the same session clock.
6. **Given** a recording marked incomplete or failed, **When** it is played,
   **Then** the stored part plays and the response says it is incomplete.

---

### User Story 4 - Only the right people play or delete a recording (Priority: P1)

The owner plays, reads the peaks of and deletes their own Test page
recordings; nobody else can. Simulated caller and quality run recordings can
be played, and their peaks read, by the environment's testers and editors.
Everyone else is told the recording doesn't exist. Every playback, peaks
read, deletion and run deletion is audited.

**Why this priority**: A tester's voice is personal data; unauthorized
playback and exfiltration are the main threats.

**Independent Test**: Automated tests request playback, peaks and deletion as
the owner, as another tester, as an editor and as a user without a role, for
each source, and check the outcome and the audit record.

**Acceptance Scenarios**:

1. **Given** a finalized Test page recording, **When** its owner requests playback,
   peaks or deletion, **Then** the request succeeds.
2. **Given** a Test page recording, **When** any other user requests playback,
   peaks or deletion, testers and editors of the environment included,
   **Then** the request fails as not found.
3. **Given** a finalized simulated caller or quality run recording, **When** a user with
   the tester or editor role in the environment requests playback or peaks,
   **Then** it succeeds; any other user gets not found.
4. **Given** a finalized simulated caller or quality run recording, **When**
   its owner (the run starter) completes individual or run deletion, **Then**
   it is deleted; a deletion request from anyone else fails as not found.
5. **Given** any playback, peaks read, deletion or run deletion, **When** it
   succeeds or fails, **Then** an audit record holds the user, recording id
   (or run id), action, time and outcome, and no audio or text.
6. **Given** a recording that doesn't exist or was deleted, **When** anyone
   requests it, **Then** the response is the same not-found answer as for a
   recording they may not see.

---

### User Story 5 - Consumers draw a waveform per turn (Priority: P2)

A consumer screen draws a small waveform for each turn of a recorded call. It
asks for the peaks of a time range of one track and gets them at a fixed
resolution without downloading the audio.

**Why this priority**: Waveforms make the playback screens usable but are not
needed to hear a call.

**Independent Test**: Request peaks for a whole recording and for a range
inside it, per track, and check their count, their resolution and that they
match the stored audio.

**Acceptance Scenarios**:

1. **Given** a finished recording, **When** peaks are requested for a time
   range and a track, **Then** the peaks for that range are returned at a fixed
   resolution of 50 per second.
2. **Given** a range that extends past the end of the recording, **When** peaks
   are requested, **Then** only the recorded part is returned and the response
   states the recording's duration.
3. **Given** an invalid range (negative, reversed or too long), **When** peaks
   are requested, **Then** the request is refused with a validation error.

---

### User Story 6 - Recordings are deleted on time (Priority: P1)

An operator relies on recordings being deleted automatically 30 days after
they started, or earlier when the owner deletes them or deletes their run
through the run deletion operation, so that no tester's voice outlives its
purpose.

**Why this priority**: The constitution requires documented retention and
deletion before any audio is kept.

**Independent Test**: Check the environment's storage rule for the 30-day
retention from recording start, delete a recording through the interface and
check it is gone, and delete the recordings of a synthetic run id through the
run deletion operation and check they are all gone.

**Acceptance Scenarios**:

1. **Given** a recording that started more than 30 days ago, **When** the
   storage lifecycle runs, **Then** the recording, its metadata and its peaks
   are deleted.
2. **Given** the owner deletes a finalized recording, including a failed or
   incomplete one, **When** the delete completes,
   **Then** its audio, metadata and peaks can no longer be read, and no
   version or long soft-deleted copy remains.
3. **Given** a drained synthetic run, **When** its owner retries after a
   timeout during ownership verification or deletion, **Then** the same
   operation resumes with one audit record. It reports pending without
   content until all recordings, metadata and peaks are verified gone.
4. **Given** recordings of a run, **When** anyone but the run's owner calls the
   run deletion operation for it, **Then** nothing is deleted and the answer is
   the same as for a run id without recordings.
5. **Given** a recording that was played or copied elsewhere, **When** 30 days
   have passed since it started, **Then** it is deleted; nothing extends its
   retention.
6. **Given** capture or finalization is in progress, **When** the owner
   requests individual deletion, **Then** the request is audited and returns
   the same not-found response as a missing recording, without affecting capture.

---

### User Story 7 - Recording never harms the call (Priority: P1)

A tester's call sounds the same whether it is recorded or not. When storage is
slow or unavailable, or a recording reaches its bounds, the call continues and
only the recording is marked incomplete or failed.

**Why this priority**: Call capacity and latency (Principle VI) apply to test
calls as to production ones; recording is a side effect.

**Independent Test**: Run recorded and unrecorded sessions at the slot limit
and compare first-audio latency and frame loss; inject slow and failing
storage and a size cap during a session and check the call's outcome and the
recording's state.

**Acceptance Scenarios**:

1. **Given** storage is slow or unavailable, **When** a recorded session runs,
   **Then** the call continues unaffected, the recording is marked failed or
   incomplete, and a content-free event records the reason.
2. **Given** a recording reaches the 10-minute call limit or its size cap,
   **When** the bound is reached, **Then** the recording stops and is marked
   incomplete; the call is not ended by it.
3. **Given** 5 concurrent recorded voice sessions at the slot limit, **When**
   first-audio latency and frame loss are measured, **Then** they don't differ
   from unrecorded sessions beyond the measurement's noise (SC-004).

---

### Edge Cases

- The tester stops the session within the first second: the recording is kept
  with its short tracks, or none is stored if no audio frame was exchanged.
- The browser connection is lost mid-call: the recording finishes with what was
  received and sent and is marked complete or incomplete by the same rules as
  any other end.
- An agent change during the call keeps one recording; both tracks continue on
  the same session clock.
- Audio frames of an older generation that the voice backend drops are not
  recorded.
- The caller interrupts the assistant: the assistant track keeps only the
  audio actually sent before the interruption.
- Several sessions of the same tester at different times create separate
  recordings; one session never has more than one recording.
- The backend's test recording flag is turned off while recordings exist: no
  new recordings are made; existing ones stay playable and keep their
  retention.
- The tester turned the switch on, but the backend refuses the recording when
  the session starts (for example, the flag was turned off after the page
  loaded): the session runs unrecorded and the line says "This session is not
  recorded.".
- A playback is in progress when the recording is deleted or expires: later
  range requests fail as not found.
- Text-mode sessions are never recorded; they keep their existing text
  history rules.
- A request asks for a recording by id of another environment or with a
  malformed id: not found, with no detail.

## Requirements *(mandatory)*

### Functional Requirements

#### Collection

- **FR-001**: The central voice backend MUST be the only recorder of voice
  audio, for every authorized test client; it MUST record a voice session only
  when its test recording flag is on, the session's valid test start permit
  carries the recording request and the permit's source is a test source
  (FR-003), and it MUST NOT record any other voice session. The management
  application MUST NOT capture audio.
- **FR-002**: The voice backend's per-environment recording setting MUST
  default to off. This increment MUST leave every environment off and `int`
  unbound, preserving its image pins, reviewed settings fingerprint, storage,
  monitoring and permissions from `main`. Missing or invalid settings,
  upgrade and rollback MUST preserve existing service without new recording
  activity, disclosure, access, writes, provisioning or cost. Reject invalid
  inputs before rollout. No client may record while off. Only `int` is eligible
  for separately authorized activation in #267; even then each Test page
  session requires fresh opt-in before microphone access (FR-010).
- **FR-003**: The backend MUST accept a recording request only from the test
  sources `test_lab` (the Test page), `simulated_caller` and `quality_run`. A
  request from a production, customer or telephony origin or from a non-test
  session MUST be refused even when the flag is on: the session runs
  unrecorded, the client is told it isn't recorded, and a content-free event
  records the refusal. The backend's recording policy and capture MUST be
  reusable by future call sources, but this feature MUST NOT enable any
  production, customer or telephony source; adding one is a separate change
  that the constitution's review before production use precedes.
- **FR-004**: A recorded session MUST produce two tracks, the caller audio the
  voice backend received and the assistant audio it sent, aligned to the session
  clock that turn timings (#125) and conversation records (#118) use.
- **FR-005**: Caller audio the browser never sent (for example while "Mute
  input" is on) MUST NOT be recorded; assistant audio MUST be recorded as sent,
  whether or not the browser plays it ("Mute output").
- **FR-006**: Each track MUST be stored compressed, mono, at 24 kHz, bounded by
  the 10-minute call limit and a per-track size cap; reaching a bound MUST stop
  the recording and mark it incomplete without ending the call.
- **FR-007**: A recording failure (slow or unavailable storage, encoding error,
  bound reached) MUST NOT delay, drop or end the call; the recording MUST be
  marked failed or incomplete and a content-free event MUST record the reason.
- **FR-008**: Recording work MUST stay off the audio path and use bounded
  buffers, so a recorded session's audio timing matches an unrecorded one.

#### Disclosure and consent

- **FR-009**: Before the microphone opens for a Test page voice session, and
  only when the backend's test recording flag is on, the page MUST show, in
  Speech mode directly above the Start and mute controls, one 12 px
  `--fg-subtle` line with an info icon stating that a recorded session is kept
  for playback, that only the tester can play it and that it is deleted 30 days
  after recording, with a "Record this session" switch (`role="switch"`) on the
  same row; on narrow screens the switch MUST wrap below the line.
- **FR-010**: The switch MUST be off before every session, and recording MUST
  happen only when the tester turns it on for that session (explicit opt-in);
  the choice MUST NOT carry over to the next session, a reload or another tab.
  When available, the switch decides whether the permit asks for recording; during a
  session it MUST be disabled, and the line MUST read "This session is
  recorded." when the backend accepted the recording request at session start,
  or "This session is not recorded." otherwise.
- **FR-011**: The disclosure line and the switch MUST meet WCAG 2.2 AA in both
  themes and use the design tokens (feature 117).

#### Metadata and peaks

- **FR-012**: Each recording MUST have metadata: recording id, conversation id,
  leg, owner, source (`test_lab`, `simulated_caller` or `quality_run`), run id
  when any, published revision, start time, per-track duration and size, and
  state (complete, incomplete or failed); it MUST NOT hold a transcript or other
  conversation text.
- **FR-013**: Each finished recording MUST have waveform peaks per track at 50
  per second, and the system MUST return the peaks of a requested time range
  and track.

#### Playback and deletion

- **FR-014**: The management application MUST stream a recording's audio with
  byte-range support, a start offset on the session clock and a track choice
  (caller, assistant or both mixed).
- **FR-015**: Responses to the browser MUST NOT contain storage addresses,
  shared access tokens or keys; the browser MUST reach audio only through the
  management application.
- **FR-016**: Individual deletion MUST require capture to stop and the
  recording to be finalized first. Until then even the owner MUST receive
  the same audited 404 as for a missing recording. The owner MUST be able to
  delete complete, incomplete and failed recordings, removing their audio,
  metadata and peaks. The owner of a Test page recording is the tester; the
  owner of a simulated caller or quality run recording is the run starter.
- **FR-017**: Playback MUST be streaming only; the system MUST NOT offer a
  download of the recording as a file, as an action or an interface.

#### Access and audit

- **FR-018**: A Test page recording MUST be playable, have its peaks read and
  be deleted only by its owner; testers and editors of the environment get the
  same not-found answer as everyone else. Simulated caller and quality run
  recordings MUST be playable, and their peaks readable, by users with the
  tester or editor role in the environment; only their owner deletes them,
  directly or through the run deletion operation (FR-022). Every other request
  MUST fail as not found, indistinguishable from a missing recording.
- **FR-019**: Every playback, peaks read, deletion and run deletion, allowed or
  refused, MUST write an audit record with the user, the recording id (for a
  run deletion, the run id and the number of recordings deleted), action, time
  and outcome. Authorized retries of a run deletion MUST update the same
  logical audit record; denied attempts MUST be audited separately.
- **FR-020**: The events `recording.started`, `recording.refused`,
  `recording.finished`, `recording.failed`, `recording.played`,
  `recording.deleted` and `recording.run_deleted` MUST be logged with ids,
  counts, durations, sizes, reasons and outcomes only, never audio or text.

#### Retention, deletion and residency

- **FR-021**: Recordings, their metadata and their peaks MUST be deleted
  automatically 30 days after the recording started, by a storage lifecycle
  rule.
- **FR-022**: The system MUST provide one run deletion operation that deletes
  every recording of a run id, with its metadata and peaks. Only the run's
  owner may call it; any other caller MUST get the same answer as for a run id
  without recordings. It MUST be audited (FR-019), and its request, response
  and logs MUST hold no content. When deleting a run, #156 and #167 MUST
  stop new starts and drain writers before calling it. Verification and
  deletion MUST make durable progress in bounded batches. A pending operation
  MUST return an empty 202 and resume on retry; only verified erasure permits
  an empty 204. Tests MUST use synthetic run ids and cover timeouts in both
  stages. The system MUST NOT add a conversation deletion operation.
- **FR-023**: Recordings MUST be stored privately in the environment's region,
  encrypted at rest and in transit, reached through private networking with
  managed identities only (the voice backend writes; the management
  application reads and deletes), with no replication outside the region, no
  blob versioning and no soft delete that keeps deleted audio beyond a short,
  documented window.
- **FR-024**: This feature MUST NOT build the copy of a recording into a
  dataset; #158 owns it, and the dataset side belongs to #130 and #145. The
  copy is bound by these rules: only a user who may play the recording
  (FR-018) may copy it, subject to the dataset's permissions; #158 tells the
  user at save time that the copy follows the dataset's access and retention;
  the original recording keeps its own access rules and its 30-day retention.

#### Documentation and evidence

- **FR-025**: The collection, access, retention, deletion and residency rules
  MUST be documented, and the threat model MUST cover unauthorized playback,
  exfiltration and accidental production recording, before the flag is turned
  on in `int`. The security documentation MUST state that a jurisdictional
  recording and disclosure review is still required before any production
  recording, which this feature doesn't enable. Non-production test recording,
  `int` included, has no separate jurisdictional review as a prerequisite; the
  separate proposal #198 is not a dependency.
- **FR-026**: The documentation MUST cover, in the same change: the recording
  rules, threat model and production review requirement in the security
  documentation; the permit's recording request and the playback, peaks,
  delete and run deletion interfaces as versioned contracts in the
  conversation endpoints documentation; the recording flow as a Mermaid
  sequence in the architecture documentation; the capacity measurement; the
  recording events in the monitoring runbook; a new recordings runbook
  (retention, deletion requests, failures); and the backend flag with its
  disabled `int` state and separate activation path in the configuration guide.

### Key Entities

- **Recording**: The kept audio of one recorded voice leg: id, conversation id,
  leg, owner, source, run id when any, revision, start time, state and the two
  tracks. Owned by one user (the tester, or the user who started the run);
  deleted by the owner, through the run deletion operation, or 30 days after
  it started.
- **Track**: One direction of a recording (caller or assistant): compressed
  mono audio at 24 kHz, its duration, size and offset on the session clock.
- **Peaks**: Per-track waveform maxima at 50 per second, read by time range.
- **Recording audit record**: One playback, peaks read, deletion or run
  deletion: user, recording id (or run id and count), action, time and
  outcome.
- **Test recording request**: The flag in a test start permit that asks the
  voice backend to record the session, with the source and run id.
- **Test recording flag**: The voice backend's per-environment setting that
  makes recording available to authorized test clients; off by default and
  not enabled by this increment.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In automated tests, 0 recordings exist for any voice session
  without the permit's recording request, with the backend's test recording
  flag off or from a non-test source, across every combination of flag,
  request and source. No checked-in environment enables capture. Compared
  with `main`, `int` has zero configuration changes and zero additional
  recording resources, alerts or grants. With defaults, absent settings,
  rejected invalid settings, upgrade and rollback, existing calls and
  the reviewed fingerprint remain intact. Recording controls stay hidden;
  tests show zero new recording-related live effects or billable operations.
- **SC-002**: In automated tests, every playback, peaks read and deletion by a
  user who isn't allowed returns not found, and 100% of them leave an audit
  record.
- **SC-003**: From playback initiation at any valid offset of a finished
  recording, the client renders the first sample within 2 seconds, including
  silent starts. At audible starts it also produces audible output within
  the same 2 seconds. Preserve silence and the shared session clock. Measure
  both cases in `int` under #267 after authorized deployment; a network response alone
  is not evidence of playback.
- **SC-004**: With 5 concurrent recorded voice sessions at the slot limit, the
  p95 first-audio latency is within 10% and frame loss within 0.1 percentage
  points of unrecorded sessions, measured in `int` under #267 after the authorized
  deployment and recorded in the capacity documentation.
- **SC-005**: 100% of recordings that started more than 30 days ago are gone
  within 1 day after that, and a completed individual or run deletion
  leaves nothing readable.
- **SC-006**: Log, metric and audit samples from recorded sessions contain no
  audio bytes and no conversation text, shown by automated tests.
- **SC-007**: Under injected storage failures, 100% of recorded calls complete
  as they would unrecorded, and every affected recording is marked failed or
  incomplete with a content-free event.

## Assumptions

- **Today's Test page is Test Lab.** Until #132 ships, the Test page in Speech
  mode carries the disclosure and switch only when available; #132 moves them.
- **Control names.** The issue's "Mute microphone" and "Mute replies" are
  today's "Mute input" and "Mute output".
- **Simulated callers and quality runs don't exist yet.** This feature defines
  their sources, the permit's source and run id, and the role rule; the runs
  themselves (#156, #167) start sessions with the recording request when they
  ship. The automated tests exercise these sources through the permit.
- **Run recordings belong to the run's starter.** The owner key in a simulated
  caller or quality run permit is the user who started the run, so that user
  is the owner who may delete the run's recordings, one by one or all at once
  through the run deletion operation.
- **Session clock.** Turn timings (#125) and conversation records (#118) are
  not built yet; this feature defines the session clock as the time since the
  voice backend's `ready`, and those features adopt it.
- **The voice backend records.** The central voice backend sees both
  directions of every test voice session, whichever authorized test client
  started it, so it is the only recorder; the management application shows
  the controls, reads, serves and deletes (maintainer decision, PR comment
  7737169955).
- **`int` is a non-production test environment.** `int` is the internal test
  environment (`docs/environments.md`), so turning the flag on there is
  non-production test recording and needs no separate jurisdictional review.
  This feature performs or attests to no review.
- **The in-call line reports the start decision.** The line shows whether the
  backend accepted the recording request when the session started; a later
  recording failure shows in the recording's state, not during the call.
- **Transcripts are unchanged.** Voice transcripts stay volatile; #121 decides
  their retention.
- **Accessibility level.** The constitution requires WCAG 2.2 AA (Principle
  XVII), which includes the issue's WCAG 2.1 AA.

## Out of Scope

- Image publication, environment binding, live qualification and activation
  ([#267](https://github.com/PerfectThymeTech/allegro/issues/267)). SC-003/004
  remain required there; synthetic checks are not live evidence.
- Playback and waveform screens (#156, #167, #158, #130).
- Audio judges (#155).
- Test Lab's live waveforms (#132).
- Recording production, customer or telephony calls, and the jurisdictional
  review that must precede it.
- Copying a recording into a dataset (#158).
- Deleting conversations; only owner and run deletion delete recordings.
- Transcript storage (#121).
- Dataset storage and its personal-data classification (#130, #145).
- Downloading recordings as files.
