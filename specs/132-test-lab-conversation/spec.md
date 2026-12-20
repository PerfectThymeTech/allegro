# Feature Specification: Console v2 · Test Lab conversation

**Feature Branch**: `copilot/feature-console-v2-test-lab-conversation`

**Issue**: [#132](https://github.com/PerfectThymeTech/allegro/issues/132) ·
[Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176), 2026-12-15 scope

**Created**: 2026-12-20

**Status**: Draft

**Input**: Testers need to try the published experience by voice or text, see
who replied and understand how a test ended, without mixing conversations.

**Track**: Enhanced. Showing agent names to tester-only users and keeping
transcripts visible after End affect sensitive data handling. Assess disclosure,
failure, cost and recovery with affected domain owners before intent approval.
This increment does not authorize activation.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Try a text conversation (Priority: P1)

As a tester I want to ask a question and read the reply without opening my microphone.

**Why this priority**: Text works even when audio is unavailable.

**Independent Test**: With microphone permission denied, send a multiline message
and follow a formatted answer through a handover.

**Acceptance Scenarios**:

1. **Given** a fresh or reloaded page, **when** I read the empty thread,
   **then** nothing has connected and no prior conversation is visible.
2. **Given** a valid first message, **when** I send it, **then** I see one Text
   conversation, my trimmed message once and a written reply without audio.
3. **Given** an earlier reply, **when** control passes to another agent, **then**
   “Now with” changes but the earlier reply keeps its author and no turn is added.

---

### User Story 2 - Talk and control my audio (Priority: P1)

As a tester I want to hear and read a voice response and control what I send and hear.

**Why this priority**: A caller test must respect microphone permission and privacy.

**Independent Test**: Start Voice with synthetic speech, exercise each mute
separately, then repeat with permission blocked.

**Acceptance Scenarios**:

1. **Given** voice is available, **when** I press the mic and grant access,
   **then** I can speak, hear the answer and see both transcripts and clip durations.
2. **Given** a live call, **when** I mute capture, **then** new speech is not
   sent. **When** I mute replies instead, **then** I still see the answer.
3. **Given** denied permission, **when** I try Voice, **then** no call starts,
   the mic explains how to recover and I can still start Text.

---

### User Story 3 - Finish or replace a test (Priority: P1)

As a tester I want to review the ending, then start again without carrying over history.

**Why this priority**: Overlapping tests consume scarce capacity and can mix private data.

**Independent Test**: Exercise Text to Voice and Voice to Text, cancelling first,
then confirming with delayed cleanup. Repeat after a service ending and a failure.

**Acceptance Scenarios**:

1. **Given** a live test, **when** I cancel replacement, **then** the same test,
   thread, agent and running clock remain.
2. **Given** confirmation, **when** cleanup is pending, **then** no new test
   starts. **When** cleanup completes, **then** the chosen channel starts fresh.
3. **Given** a manual or service ending, **when** cleanup completes, **then**
   I see the final time and read-only thread. A failure instead explains what
   went wrong and whether I can retry.

---

### User Story 4 - Operate Test Lab without a mouse (Priority: P1)

As a keyboard or screen-reader user I want to operate the session and follow replies once.

**Why this priority**: Streaming fragments and global shortcuts can make a conversation unusable.

**Independent Test**: Complete both journeys by keyboard in each theme, with
reduced motion and assistive technology, including at narrow widths.

**Acceptance Scenarios**:

1. **Given** a reply arriving in pieces, **when** it completes, **then** I hear
   one announcement. If I scrolled back, the view stays where I was reading.
2. **Given** focus on the side-panel tabs, **when** I use arrow keys, **then**
   the selected tab and its associated panel change without affecting the test.
3. **Given** a live conversation, **when** I try the other channel's shortcut,
   **then** it neither starts a second session nor interrupts the current one.

### Edge Cases

- Check whitespace-only messages and trimmed multibyte input at 4,096 and
  4,097 bytes. Invalid first input must not create a session.
- Repeat Start, Send and End during startup or cleanup. Late permission,
  transcript, audio or close events cannot affect a new attempt.
- Exercise missing agent names, interrupted replies and a final goodbye.
  Never substitute an identifier or invented name.
- Check role loss, a second tab, full capacity, device loss, unsupported
  output selection and leaving while permission is outstanding.
- Exercise long threads and untrusted formatting. Preserve the existing
  limits and safe failure behavior rather than retaining extra content.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: In Console v2, `/test` MUST mark “Test Lab” current and require
  both editor and tester, or tester alone when `TESTER_ONLY_TESTS` is enabled.
  Others see “Role required”. The server MUST repeat this check for tickets,
  connections and every data request, including agent names.
- **FR-002**: Show “Test Lab” and “Start a voice or text session. See what
  happens behind every turn.” End the header actions with a primary plus-icon
  “New session”. Open and reload MUST NOT resume a session, issue a ticket,
  access the microphone or contact a model.
- **FR-003**: Initially show a neutral dot, “Not started” and “Type a message
  or press the mic to start a session.” Hide “Now with”, mute controls and End.
  The first valid send starts Text; the mic starts Voice. “New session” offers
  Voice or Text before connecting. Show “Connecting…” until ready.
- **FR-004**: Each conversation MUST have exactly one channel. Accept only
  that channel's input, show only applicable controls and hints, and explain
  accessibly that the other channel requires “New session”. Typing in Voice
  cannot stop listening or send text. Mic and Space cannot start Voice in Text.
  Never request or display a channel switch.
- **FR-005**: Show a live dot, “Live”, monospaced elapsed time (mm:ss since
  admission), a separator, one labelled Voice or Text chip with its icon and
  right-aligned “Now with” and agent chip. Use the current agent's name from
  the tested revision, never its ID or a draft. A handover changes only the
  current name, not past replies or the thread. Tester-only access MUST NOT
  reveal editor configuration.
- **FR-006**: Label the text box “Message” with placeholder “Type a message”.
  Enter or “Send” sends trimmed text; Shift + Enter inserts a newline. Disable
  Send for blank input. Block over 4 KiB of UTF-8 with “Messages can be at most
  4 KiB.” Accept exactly 4 KiB. Text replies are written only.
- **FR-007**: Give the mic a name for its current action and exposed pressed
  state. When voice input is available, Space outside text fields, buttons and
  selects toggles the mic without scrolling or overriding focused controls.
  While listening, show “Listening… speak now”, a pulse and a 12-bar wave.
  Explain “Replies are spoken in voice turns”.
- **FR-008**: In Voice, “Mute microphone” stops capture and “Mute replies”
  silences local playback independently. Expose each pressed state. Neither
  changes the remote session, agents, history or transcript delivery.
  [NEEDS CLARIFICATION: How do the mic toggle and microphone mute interact?]
- **FR-009**: Keep “Microphone”, “Output”, “Refresh devices” and “Choose
  output device” where supported, with system default fallback.
  [NEEDS CLARIFICATION: Where should testers find device controls?]
  Obtain microphone permission before requesting a voice ticket. On denial
  warn on the Voice option, disable the mic and explain “Microphone access is
  blocked. Allow it in your browser to talk, or keep typing.” Keep Text available.
- **FR-010**: Preserve [#122](https://github.com/PerfectThymeTech/allegro/issues/122)
  before any mic start: only when available, disclose owner-only playback and
  30-day deletion and offer “Record this session” off by default. Lock the choice
  during startup and the call, show the accepted recording state, and clear the
  choice between attempts. Unverified availability means no switch and no
  recording. Live clips never depend on recording.
- **FR-011**: Place agent bubbles left (avatar “A”, label “Allegro”) and
  caller bubbles right (“You” for both). Show channel, elapsed time at the
  turn and, for replies, the replying agent's name. Voice replies are spoken
  and transcribed. Both voice speakers' bubbles show transcript, waveform from
  local audio levels and monospaced duration in tenths of a second. The page
  MUST NOT save audio or offer clip playback.
- **FR-012**: Preserve the existing safe subset of Markdown for text replies,
  with HTTPS links only. Treat all other input as inert text. Progress and
  “Older parts of this conversation were condensed.” are quiet, unspoken
  status rows, not replies.
- **FR-013**: Expose “Conversation” as a polite live log. Announce each
  completed turn once, never individual fragments or decorative avatars.
  Follow new turns only when already at the bottom. Preserve the reading
  position otherwise.
- **FR-014**: The small danger “End” button with stop icon MUST stop media
  promptly. Show “Ended” only after confirmed cleanup, freeze the final time
  and keep the thread read-only until “New session” or leaving. Leaving stops
  the test, discards local content and shows a notice on the next console page.
- **FR-015**: During a live test, “New session” MUST ask “End this session and
  start a new one?” with “Cancel” and “End and start new”. Cancel preserves
  the current test. Confirmed replacement MUST wait for cleanup before a new
  admission, even in the same channel. Use a new conversation ID, empty thread,
  fresh clock and current publication without inheriting history or agent.
- **FR-016**: Preserve the service goodbye and append the applicable status:
  “The call ended because there was no response.”, “The call reached its time
  limit and ended.” or “The call was ended by the service.” Keep the ended thread.
- **FR-017**: On failure show “Failed” and an alert with the existing reason,
  including “Work unavailable” or “Another test is active or an earlier test
  is still being cleaned up”. When a slot is freed show “You can start a new
  test in a few seconds.” Never imply unconfirmed cleanup succeeded.
- **FR-018**: Above the thread show warning callouts for empty rules (“Platform
  rules for voice are empty” or the text equivalent) and “Custom platform rules
  have no handover rules. Handovers may be less accurate.” when applicable.
- **FR-019**: Under “Behind the scenes”, provide arrow-navigable “Trace views”
  tabs “Trace” and “Session”. Initially show “No turns yet. Talk or type to see
  what happens behind each turn.” and “No session yet.” respectively.
- **FR-020**: Follow #132's visual measurements and theme colors in light and
  dark. Use a 24 px heading, 14 px card radii and gap, a 424 px panel and card
  height of viewport minus top bar and 124 px (minimum 560 px). At 1180 px
  and below stack the panel underneath with automatic height; below 768 px
  use Menu. Keep bubbles at most 80% wide, avatars 30 px, waveforms 22 px,
  mic 50 px, message and Send controls 42 px high and tabs 38 px high.
- **FR-021**: Meet WCAG 2.2 AA, including full keyboard operation, visible
  focus with at least 3:1 contrast on Message and text on chips. Reduced motion
  MUST stop the live dot animation, listening pulse and wave.
- **FR-022**: Maintain one active test per manager, at most five slots and
  existing admission for each voice session and each text request. No overlap
  during startup, cleanup, failure or retry. Preserve the ten-minute limit.
- **FR-023**: Keep display content in volatile browser memory only (128 rows,
  256 KiB aggregate, 64 KiB transcript). Keep permits, messages, transcripts
  and audio out of page addresses, browser storage and server-backed page
  state. Voice transcripts remain session-only; existing text history remains
  owner-only for 30 days after the last turn. Preserve the text retention notice.
  Record correlated start, end and failure events without content or secrets.
- **FR-024**: Keep the v2 candidate off by default and in every deployment.
  Verify unchanged legacy Test behavior on upgrade, missing or invalid settings
  and rollback. Document Test Lab usage, endings, privacy and recovery with a
  session flow diagram in the management and configuration guidance.

### Key Entities *(include if feature involves data)*

- **Test session**: One tester's conversation, channel, tested revision, current
  agent, elapsed time and outcome. Cleanup determines when a new test is safe.
- **Turn**: One caller contribution or agent reply with its original speaker,
  channel and time. A voice turn has a transcript and temporary level summary.
- **Status or alert**: A progress, ending or failure message, never an extra turn.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In every role and tester-only setting combination, only authorized
  testers can use Test Lab. Entry and reload produce zero starts or permission prompts.
- **SC-002**: Both channel journeys complete by keyboard alone in both themes
  at desktop, 1180 px, 768 px and 320 px. Every completed turn is announced
  once; no fragment, avatar or handover is announced as a separate turn.
- **SC-003**: In both replacement directions, cancellation preserves the test
  and confirmation produces exactly one fresh conversation after cleanup.
  No run overlaps sessions, leaks a prior turn or admits a sixth slot.
- **SC-004**: After manual End and all three service endings, testers can read
  the final thread and time but cannot send. After denied audio they can
  complete a text test without reloading. Failures show the applicable recovery.
- **SC-005**: At the message, thread and time limits, no run exceeds the
  stated bounds or leaves private content in persistent page data or logs.
  No recording choice survives a new attempt and no deployment enables v2.

## Assumptions

- Use the isolated v2 shell (#127), controls (#123), display components (#124)
  and audio visuals (#128). The environment owner controls separate activation.
  The written single-channel criteria supersede mixed-mode screenshots.
- Preserve existing text and voice service contracts and feature 007's
  browser-only mutes. Voice fragments carry timing, not an explicit completion
  signal. Planning must demonstrate how to group and announce interrupted and
  final speech without treating each fragment as a turn.
- No switching, recaps, switch notices, cross-channel memory or new voice
  transcript retention (#121). No turn telemetry (#125), new waveform primitives,
  trace chips or details (#141), revision or voice pickers or Session details
  (#142), dataset saving (#158), judging, replay or comparison (#159), or
  simulated caller creation (#160). Later header actions precede “New session”.
