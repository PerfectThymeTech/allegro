# Feature Specification: Test Lab voice choice and Session tab

**Feature Branch**: `copilot/feature-console-v2-test-lab-voice-choice`

**Issue**: #142 · Parent #176

**Created**: 2026-12-26

**Status**: Draft

**Input**: Add a Voice choice to the Test Lab header in Console v2 and fill the
Session tab with the facts of the running test. Finish the look of the composer
and the thread.

Today a test always uses the voice of the published revision, so hearing another
voice in a real conversation means publishing it first. The facts a tester needs
for a bug report, such as the conversation id, aren't shown.

```sdd-scope
{
  "repair": false,
  "expected": "In Console v2 a tester can try another voice in their own test session, and read and copy the facts of that session, without changing anything for callers.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers in Console v2 see new controls and session facts."},
    "intentChanged": {"value": "yes", "fact": "Until now a test always used the published voice, and the Session tab was empty."},
    "interaction": {"value": "yes", "fact": "New Voice list, restart dialog, copy buttons and Session tab, and a new look for the composer and thread."},
    "interface": {"value": "yes", "fact": "The start permit gains an optional voice, and the session facts sent to the browser gain the conversation id."},
    "data": {"value": "no", "fact": "Nothing new is stored. The chosen voice lives only in the page and the start permit."},
    "access": {"value": "no", "fact": "Test Lab keeps its roles. Anyone who may start a test may choose a voice."},
    "security": {"value": "yes", "fact": "The signed, single-use start permit changes, and the server must refuse unknown voices and altered permits."},
    "privacy": {"value": "yes", "fact": "Agent names and settings may be shown to editors but not to testers without that role. No content is newly stored or logged."},
    "breaking": {"value": "no", "fact": "A permit without a voice works as before, and public conversation endpoints keep refusing a voice."},
    "destructive": {"value": "no", "fact": "No stored data is changed or removed."},
    "irreversible": {"value": "no", "fact": "Console v2 is off everywhere, and the change can be reverted."}
  }
}
```

Acceptance scenarios: US1 1-7, US2 1-6 and US3 1-2 below are new cases.

## Clarifications

### Session 2026-12-26

[Reply to P142-1](https://github.com/PerfectThymeTech/allegro/pull/389#issuecomment-8097499863),
decided by Copilot under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted from his account. These aren't his personal decisions.

- Q1: Is this the right reading of the images? → A: Yes, without the parts that
  other issues own. Small layout details are left to the agent.
- Q2: Is updating the existing diagram enough? → A: Yes. Update the one in the
  Test Lab section; no second diagram.
- Q3: What does a tester without the editor role see? → A: "Published voice", no
  mark in the list and no Idle timeout. The server leaves these values out;
  hiding them in the browser isn't enough.
- Q4: Who starts the new session after a restart? → A: The tester presses the
  microphone. The dialog says so.
- Q5: How long does a chosen voice last? → A: Until it is changed, or the page is
  left or reloaded.
- Q: What if a tester without the editor role picks the revision's own voice? → A:
  It stays a picked voice like any other, so the page doesn't reveal which voice is
  published (agent decision Q6)

Visual decision: Q1 A, the layout in the images without the parts of #347, #141, #158, #160 and #121. Reading order: header with **Voice** and **New session**, session bar, frameless thread, composer with the microphone first, **Behind the scenes** with **Trace** and **Session**.

Diagram decision: required

## User Scenarios & Testing *(mandatory)*

The conversation page works as approved in
[#346](../346-test-lab-page/spec.md) and
[#132](../132-test-lab-conversation/spec.md). The scenarios below cover what is
new.

### User Story 1 - Try another voice (Priority: P1)

A tester picks another voice and hears it in a real conversation. Callers and
other testers notice nothing.

**Why this priority**: Without it, hearing a voice means publishing it.

**Independent Test**: Pick a voice, start a voice session and hear it. Check that
the configuration and a second tester's session are unchanged.

1. **Given** the Test Lab header, **when** the tester opens **Voice**, **then**
   the list shows the voices of the catalog and marks the revision's own voice.
2. **Given** no running voice session, **when** the tester picks a voice,
   **then** their next voice session uses it, and nothing is saved in the
   configuration.
3. **Given** a running voice session, **when** the tester picks another voice,
   **then** a dialog asks "Restart the session?" and says that the session ends
   and a new one starts once they press the microphone.
4. **Given** that dialog, **when** the tester cancels, **then** the session and
   the old voice stay.
5. **Given** a session that is starting or stopping, **when** the tester looks at
   **Voice**, **then** it is disabled and says why.
6. **Given** a voice that isn't in the catalog, or a changed, reused or expired
   start permit, **when** a session is requested, **then** the server refuses it.
7. **Given** another tester or a caller, **when** their session starts, **then**
   it uses the voice of the published revision.

### User Story 2 - Read and copy the session's facts (Priority: P1)

A tester sees what the session runs on and copies its ids into a bug report.

**Why this priority**: A bug report without these ids is hard to follow up.

**Independent Test**: Open the Session tab before, during and after a text and a
voice session, and copy both ids.

1. **Given** a running or ended session, **when** the tester opens **Session**,
   **then** it lists Revision, Conversation, Entry agent, Voice, Idle timeout and
   Retention, taken from the revision the session runs on.
2. **Given** a voice chosen for this test, **when** the tab shows it, **then** it
   is marked "test only".
3. **Given** Revision or Conversation, **when** the tester uses its copy button,
   **then** the full id is copied and a short message confirms it, for example
   "Revision id copied".
4. **Given** the browser refuses to copy, **when** the tester tries, **then** the
   message says "Couldn't copy. Select the id and copy it."
5. **Given** no session yet, **when** the tester opens the tab, **then** it shows
   what the next session will use, and Conversation reads "Starts with the first
   message".
6. **Given** a revision published during a session, **when** the tab is open,
   **then** it keeps the facts of the revision the session runs on.

### User Story 3 - Show names only to editors (Priority: P1)

Editors see which agent is speaking. A tester without that role learns nothing
new about the configuration.

**Why this priority**: The page must not widen access to configuration.

**Independent Test**: Hold a conversation with a handover as an editor and as a
tester without that role, and compare what each one sees and receives.

1. **Given** an editor, **when** an agent speaks or takes over, **then** the
   conversation shows that agent's name, and the Session tab names the entry
   agent.
2. **Given** a tester without the editor role, or a missing name, **when** they
   use the page, **then** they see "Agent", and the server sends them no name or
   setting that they can't see today.

### Edge Cases

- The catalog can't be loaded: **Voice** is disabled and says why. Tests still
  start with the revision's own voice.
- Nothing is published: no session can start, and **Voice** and the tab say so
  instead of showing invented values.
- A new session is refused after a restart: the page shows today's notice. The
  old session isn't brought back.
- Cleanup of the old session isn't confirmed: no new session starts, as today.
- Picking the voice that is already in use changes nothing and asks nothing. A
  tester without the editor role who picks the published voice by name during a
  session with "Published voice" is asked, as for any other voice.
- Picking a voice during a text session doesn't interrupt it. It applies to the
  next voice session.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 - Voice list**: The Test Lab header MUST have a **Voice** button that
  shows the voice the next voice session uses, and a list of all catalog voices
  that marks the revision's own voice. For a tester without the editor role, the
  button MUST say "Published voice" until they pick one, and the list MUST have
  no mark. A voice they picked is shown by name.
- **FR-002 - Effect**: A chosen voice MUST apply only to the tester's own voice
  sessions. It MUST NOT change the configuration, other sessions or callers. It
  MUST last until the tester changes it, or leaves or reloads the page. For an
  editor, picking the revision's own voice removes it. For a tester without the
  editor role, it MUST act like any other picked voice, and picking "Published
  voice" removes the choice.
- **FR-003 - Restart**: Choosing another voice in a running voice session MUST
  ask first. Cancel or Escape MUST keep the session and the voice. Confirming
  MUST end the session and wait for cleanup. The new session MUST start with the
  new voice only when the tester presses the microphone; the dialog MUST say so.
  A recording choice MUST NOT carry over.
- **FR-004 - Unavailable**: While a session starts or stops, or when the list
  can't be loaded, **Voice** MUST be disabled and say why.
- **FR-005 - Server checks**: The voice MUST travel only in the signed,
  single-use start permit of a voice test. Both the management server and the
  conversation service MUST check it against the catalog, and MUST refuse unknown
  voices, a voice for a text session, and changed, reused or expired permits.
  Public conversation endpoints MUST keep refusing a voice.
- **FR-006 - Session facts**: The Session tab MUST list Revision, Conversation,
  Entry agent, Voice, Idle timeout and Retention for a running or ended session,
  from the revision it runs on. A voice chosen for the test MUST be marked "test
  only". Without a session, the tab MUST show what the next one will use.
  For a tester without the editor role, the tab MUST leave out Idle timeout and
  show "Published voice" unless they picked a voice.
- **FR-007 - Copy**: Revision and Conversation MUST each have a copy button that
  copies the full id and confirms it, or explains how to copy by hand.
- **FR-008 - Retention**: Retention MUST say what is kept for this channel, for
  how long and who can see it. Text: the conversation, 30 days after the last
  message, only its owner. Voice: no transcript is stored; a recording exists
  only if the tester turned it on, for 30 days, only its owner can play it.
- **FR-009 - Names and access**: Editors MUST see agent names in the conversation
  and the Session tab. Testers without the editor role MUST NOT see or receive
  names or settings that they can't see today. They, and anyone when a name is
  missing, MUST see "Agent".
- **FR-010 - Look**: The composer MUST have a round microphone button at its
  left, a placeholder in the message field and the keyboard hints. The thread
  MUST have no frame. The tester's bubbles MUST be on the right with a "You"
  avatar and the agent's on the left with an "A" avatar, and voice and text
  bubbles MUST have different tints.
- **FR-011 - Use**: All new controls MUST work with the keyboard and a screen
  reader, and in both themes and the narrow layout.
- **FR-012 - Privacy**: Nothing new is stored. Logs MAY name the chosen voice and
  ids, but MUST NOT contain content.
- **FR-013 - Off**: Console v2 MUST stay switched off in every environment, and
  today's test page MUST stay unchanged.

### Key Entities

- **Test voice**: the voice a tester picked for their own test sessions. It is
  never saved.
- **Start permit**: the signed, single-use permission to start one test session.
  It can now carry a test voice.
- **Session facts**: the ids and settings of the session on the page.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A tester hears any catalog voice in a real conversation without
  publishing, in every tested case.
- **SC-002**: In all tests, choosing a voice leaves the configuration, other
  test sessions and caller sessions unchanged.
- **SC-003**: Every unknown voice and every changed, reused or expired permit in
  the tests is refused before a voice connection opens.
- **SC-004**: A tester without the editor role receives no agent name, and no
  setting that they don't receive today.
- **SC-005**: A tester can copy the full revision and conversation ids with the
  keyboard alone.
- **SC-006**: Today's console and the public conversation endpoints behave as
  before in all their existing tests.

## Assumptions

- #346 is merged, so the conversation page exists.
- Retention follows what the product tells testers today. Optional conversation
  records, which hold no content and are switched off everywhere, aren't listed.
- For a voice test, Conversation shows the id of that voice session. For a text
  test, the id appears with the first message.
- Entry agent stays the agent that started the conversation. After a handover,
  the session bar and the bubbles show who is speaking.

## Out of Scope

- Testing a draft or an earlier revision (#347), turn details (#141), voice
  samples (#152), saving or judging a conversation (#158, #159), simulated
  callers (#160), changing the published voice (#137) and switching channel
  within one conversation (#121).
- Switching Console v2 on (#297) and its open reviews (#299).
