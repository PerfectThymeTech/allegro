# Feature Specification: Console v2 · Test Lab conversation

**Feature Branch**: `copilot/feature-console-v2-test-lab-conversation`

**Issue**: [#132](https://github.com/PerfectThymeTech/allegro/issues/132)
(updated 2026-12-20 23:34 UTC) · [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-20

**Status**: Draft · first merge only

**Outcome**: In Console v2, testers use `/test` to try one voice or text
conversation, follow the active agent and review how it ended. Changing
channels means starting a new conversation, never continuing the old one.

**Track**: Enhanced under Constitution v7. A read-only thread after End
needs privacy review before intent approval. No new access, retention or
activation is authorized by this draft.

## Clarifications

### Session 2026-12-20

[PR #294, revised round 1](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7896975645)
clarifies the specification only.

- Q: How should the conversation and side panel fit together? → A: Keep the bar, thread and composer together, with the panel on the right above 1180 px and below at 1180 px or less (Q1 A, FR-009).
- Q: May tester-only users receive additional agent names? → A: No. Use an already authorized display name or a neutral agent label, never raw IDs or additional configuration (Q2 A, FR-005).

### Session 2026-12-21

- Q: When does a displayed voice turn finish? → A: After one second without new transcript text, or sooner on speaker change or session end. Announce it once; later words start a new turn without repeating earlier text. Presentation only ([round 2 Q1 A](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7897162907), FR-006).

## User Scenarios & Testing

### 1. Test by text without a microphone (P1)

From an idle page, send a multiline message by keyboard. Verify one written
reply, no microphone request and correct attribution after handover: an
authorized name when available, otherwise a neutral label.
Scroll up during the reply: the view stays put and only the completed turn
is announced.

### 2. Speak and control audio (P1)

Start Voice with simulated permission and speech. Check the spoken reply,
transcripts and waveforms. If “Your balance” and “is zero” arrive half a
second apart, hear one announcement; two seconds apart, hear two without
repeating “Your balance”. Mute capture and playback separately. Repeat with
permission denied: no voice ticket or call starts and Text still works.

### 3. Review an ending or start fresh (P1)

In either channel, cancel a replacement and verify the same session continues.
Confirm a replacement with cleanup delayed: the other channel starts only
after cleanup. End the new test and verify its thread remains readable but
accepts no input.

### Edge Cases

- Blank or oversized input cannot start a test. Check multibyte text just
  at and above the limit.
- Repeated starts, a second tab, late permission or events from a stopped
  session cannot cause overlap or change the next conversation.
- On timeout, failure or navigation, preserve the existing reason or recovery
  notice. Pending cleanup is not a successful end.

## Requirements

### Functional Requirements

- **FR-001 — Access.** Enforce editor plus tester on the server for the page,
  permits, sockets and every data call. Allow tester alone only under
  `TESTER_ONLY_TESTS`. Opening or reloading starts idle: no ticket, microphone
  access, model contact or resumed session.
- **FR-002 — Start.** The first valid send starts Text; an explicit mic action
  starts Voice. **New session** offers both. Distinguish idle, connecting,
  live, ended and failed. Only the selected channel accepts input. Neither
  typing nor a shortcut may change channels or start a parallel test.
- **FR-003 — Text.** Enter sends trimmed text, Shift+Enter adds a line and
  Space in Message is text. Reject empty messages and those over 4 KiB UTF-8.
  Keep replies written only and use the existing formatting allowlist.
- **FR-004 — Voice.** Obtain mic permission before admission; explain denial
  and keep Text available. Use a keyboard-accessible **Audio devices** popover
  by the mic. Mic and microphone mute reflect one listening state, inversely.
  Space toggles capture only when available and outside interactive controls.
  Mute reply playback independently. Both mutes act locally without losing
  transcripts. Show voice duration and waveforms from in-memory levels only.
- **FR-005 — Attribution.** Show channel, elapsed time and current agent.
  On admission and handover, use the tested revision's display name only if
  already authorized and available; otherwise use a neutral agent label.
  Keep tester-only permissions unchanged. Never display raw IDs or supply
  additional names or configuration to tester-only users.
- **FR-006 — Conversation.** Distinguish caller and agent bubbles from
  progress and service notices. Announce each completed displayed turn once,
  not each fragment. For voice, accumulate one speaker's words until one
  second passes without new transcript text, the speaker changes or the
  session ends, whichever comes first. Later words start a new displayed
  turn; never reannounce earlier text. This grouping affects presentation
  only, not service behavior, consent or history. Follow new turns at the
  bottom; preserve position when reading back.
- **FR-007 — End and replace.** Require confirmation to replace an active
  test. Cancel preserves it. Stop media promptly and confirm cleanup before
  showing ended or admitting a replacement with a fresh ID, empty thread and
  no inherited agent or history. Keep the ended thread read-only until a new
  session or departure. Preserve cleanup and notices on End, failure, timeout
  and navigation; discard local content on departure.
- **FR-008 — Limits and privacy.** Keep one active test per manager, five slots
  total, ten minutes per session, 128 rows, 256 KiB per thread and 64 KiB of
  transcript. Keep permits, audio and transcripts out of URLs, browser storage,
  server-backed page state and logs. Voice transcripts stay session-only;
  text history stays owner-only for 30 days after the last turn. Preserve
  existing recording availability, disclosure and default-off consent before
  each microphone start. No new storage or recording activation.
- **FR-009 — Layout and access.** Meet WCAG 2.2 AA with keyboard operation,
  visible focus, reduced motion and both themes. Keep the session bar, thread
  and composer together in that order. Place **Behind the scenes** on the
  right above 1180 px and below the composer at 1180 px or less. Provide
  keyboard-accessible Trace and Session tabs with empty states.
  Follow shell mobile navigation below 768 px. Screenshots illustrate
  the layout, not exact dimensions, timing, copy or mixed-channel behavior.

### Key Entities

- **Test session**: One tester's conversation, channel, tested revision, current
  agent, elapsed time and outcome. Cleanup determines when a new test is safe.
- **Displayed turn**: A caller or agent bubble with its original speaker,
  channel and time. A voice bubble groups transcript text and a temporary
  level summary; it does not establish that speech has finished.
- **Status or alert**: A progress, ending or failure message, never an extra turn.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Role and boundary fixtures show zero unauthorized disclosures,
  unintended starts or violations of the capacity, consent and content limits.
- **SC-002**: Representative text and voice browser fixtures complete by
  keyboard, including handover, both mutes, permission denial and text recovery.
  Check both themes, reduced motion, responsive layout, scroll and exactly one
  announcement per completed displayed turn. Check the one-second boundary
  from the last new words, earlier speaker changes and session end, including
  no duplicate announcement when the original deadline passes.
- **SC-003**: In both replacement directions, cancellation preserves the
  session and confirmation produces exactly one fresh test after cleanup.
  Ending, failure, timeout and leaving show the appropriate notices with
  no stale input, leaked media or overlap.

## Assumptions

- Reuse the existing single-channel runtime, events and audio bridge with
  #127, #123, #124 and #128. No new protocol. Switching within a conversation
  (#121) is deferred, not a prerequisite.
- For merge, update the Test Lab guide and affected browser checks. Use
  isolated fixtures, not live calls or a device fleet. Verify the current
  shell remains the default on upgrade, invalid or absent settings and rollback.
  Keep v2 inactive everywhere until separate activation. The page owner
  checks real devices and final visual fit before release.
- Leave trace details (#141), revision and voice selection and Session content
  (#142), dataset and simulated-caller actions (#158, #160), judges, replay
  and comparison (#159), and telemetry (#125) to their own issues.
