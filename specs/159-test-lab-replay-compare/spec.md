# Feature Specification: Test Lab replay and compare

**Feature Branch**: `copilot/feature-replay-and-compare`

**Issue**: #159 · Parent #176

**Created**: 2026-12-27

**Status**: Draft

**Input**: Let Test Lab in Console v2 replay the caller's turns of the current
session as a text test, on another version or on the same one, and show both
conversations side by side.

Two checks need a lot of typing today: does my draft answer like the live version,
and does the same conversation go the same way in text as in voice? Testers have to
type every message again and compare the answers from memory.

```sdd-scope
{
  "repair": false,
  "expected": "In Console v2 a tester can replay the caller turns of the current Test Lab session as a text test, on another version or the same one, and read both conversations turn by turn.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers and editors in Console v2 see two new buttons, a confirmation, the progress and the comparison."},
    "intentChanged": {"value": "yes", "fact": "Test Lab could not replay or compare a session until now."},
    "interaction": {"value": "yes", "fact": "New buttons in the Trace tab, a version choice with a confirmation, progress with Stop, and a comparison in place of the conversation."},
    "interface": {"value": "no", "fact": "The issue decides to use the existing way to start and write a text test, without a new endpoint."},
    "data": {"value": "no", "fact": "No new kind of data is stored. A replay is a normal text test conversation, and the comparison stays on the page."},
    "access": {"value": "no", "fact": "The roles, the versions a user may test and the visible names stay as they are."},
    "security": {"value": "no", "fact": "The server checks every replay like any other text test. Tools can only read, so a replay cannot repeat an action."},
    "privacy": {"value": "yes", "fact": "The understood words of a voice session, which are not kept today, are stored as a text test conversation when the tester replays them."},
    "breaking": {"value": "no", "fact": "Without a replay, Test Lab works as before."},
    "destructive": {"value": "no", "fact": "Nothing stored is changed or deleted."},
    "irreversible": {"value": "no", "fact": "Console v2 is off everywhere, and the change can be reverted."}
  }
}
```

Acceptance scenarios: US1 1-9 and US2 1-4 below are new cases.

Visual decision: both buttons sit at the end of the Trace tab, as in the issue's image. During a replay, the comparison takes the place of the conversation. Reading order: what is compared, progress with **Stop** or later **Back to session**, then one block per caller turn: the caller's words across the full width, below them the original on the left and the replay on the right, each with agent, tools and answer. The mark for a difference is at the top of the block. On a narrow screen the replay is below the original.

Diagram decision: not required

## Clarifications

### Session 2026-12-27

Q1 and Q2 were answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/447#issuecomment-8119564256).
They were decided by Copilot under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
and posted from his account. They aren't personal decisions by him.

- Q: What happens to a text session that is still open when a replay starts? → A: It
  stays open. After **Back to session** the tester can go on writing, within the normal
  limits. If it has ended meanwhile, it is read-only and says why (P159-1 Q1: A; FR-010)
- Q: May **Replay as text** run after a voice session on a draft that has changed
  since? → A: No. The button is off and says so. **Compare with…** offers the draft as
  it is saved now (P159-1 Q2: A; FR-001, FR-002)
- Q: What can the tester do with **New session**, **Revision** and **Voice** while a
  comparison is shown? → A: Nothing. They are off and say why, because they would end or
  replace the session behind it (FR-010) (agent decision Q3)
- Q: What if a caller turn is longer than a message may be? → A: It isn't sent, its place
  says so, and the replay goes on (FR-009) (agent decision Q4)
- Q: When can agents and tools be compared? → A: When the steps of both turns are
  complete. After an interruption, a failure or a shortened list of steps the turn says
  that they weren't compared. A voice answer without an agent counts as "no agent"
  (FR-008) (agent decision Q5)

## User Scenarios & Testing *(mandatory)*

Test Lab works as approved in [#346](../346-test-lab-page/spec.md),
[#141](../141-test-lab-turn-trace/spec.md) and
[#347](../347-test-lab-revision-choice/spec.md). The scenarios below cover what is
new. "Version" means the live revision, an earlier revision or the own draft.

### User Story 1 - Compare my draft with live (Priority: P1)

An editor replays a session on another version and compares the answers turn by turn.

**Why this priority**: It shows the effect of a change before it is published.

**Independent Test**: Hold a text test on the live revision, choose
**Compare with…** and the own draft, and read both answers for every turn.

1. **Given** a session with caller turns, **when** the tester chooses
   **Compare with…**, **then** the page offers the other versions that they may test.
2. **Given** a chosen version, **when** the confirmation opens, **then** it says how
   many turns are replayed and on which version. Cancel changes nothing.
3. **Given** a running replay, **when** the tester looks at the page, **then** it
   shows the progress, for example "Turn 3 of 6", and **Stop** ends the replay.
4. **Given** the replay ended or was stopped, **when** the tester reads the page,
   **then** each caller turn appears once, with the agent, the tools and the answer
   of both conversations next to each other.
5. **Given** a turn with another agent or other tools, **when** it is shown, **then**
   it is marked in words. Differences in the text aren't marked.
6. **Given** a turn fails, **when** the replay goes on, **then** its place says that
   it failed, and the next turn is replayed.
7. **Given** more than 20 caller turns, **when** the replay starts, **then** the first
   20 are replayed and the page says so.
8. **Given** a comparison, **when** the tester chooses **Back to session**, **then**
   the session is shown as it was. An open text session can go on. If it has ended
   meanwhile, it is read-only and says why.
9. **Given** a comparison, **when** the page is reloaded, **then** it is gone.

### User Story 2 - Replay a voice session as text (Priority: P2)

A tester checks whether a conversation goes the same way in text as in voice.

**Why this priority**: It uses the same replay and adds the second question.

**Independent Test**: Hold and end a voice test, choose **Replay as text**, and
compare the answers.

1. **Given** an ended voice session with caller turns, **when** the tester confirms
   **Replay as text**, **then** its turns are replayed as text on the same version. If
   it ran on the own draft and that has changed since, the button is off and says so.
2. **Given** spoken turns, **when** they are replayed, **then** the text that was
   understood is sent.
3. **Given** an open voice session, **when** the tester looks at both buttons,
   **then** they are off and say that the session has to end first.
4. **Given** a text session, **when** the tester looks at the Trace tab, **then**
   only **Compare with…** is offered.

### Edge Cases

- The session has no caller turn yet: nothing is offered.
- An answer is still on its way: both buttons are off until it has arrived.
- The replay can't start, for example because the runtime is full, the version is
  refused or it is another person's draft: the page says why, as for any other test,
  and the session stays as it was.
- The runtime is full in the middle of a replay: that turn failed.
- The replay is stopped, reaches the ten-minute limit of a test, or loses its
  session: turns that weren't reached say "Not replayed", and the page says why.
- An open text session ends during the replay, for example after ten minutes: the
  replay goes on, and **Back to session** shows the session read-only with the reason.
- The draft that a voice session ran on was discarded: **Replay as text** is off and
  says so, as for a changed draft.
- The caller interrupted an answer: the original shows the part that was given.
- The steps of a turn are missing or incomplete on one side, for example after an
  interruption: only the answers are compared, and the turn says so.
- The voice model answered without an agent, and in text an agent did: the turn is marked.
- A caller turn is longer than a message may be (4 KiB): its place says so, and the
  replay goes on.
- The tester hides or leaves the page, or loses access: the replay ends and
  everything is cleared, as for any test today.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 - Buttons**: The Trace tab MUST offer **Compare with…** for a session with
  caller turns, and **Replay as text** if it was a voice session. While a voice
  session is open, both MUST be off and say that it has to end first. After a voice
  session on the own draft, **Replay as text** MUST be off and say so if the draft has
  changed or is gone.
- **FR-002 - Versions**: **Compare with…** MUST offer only versions that the user may
  test under #347, without the one that the session ran on. A draft that has changed
  since the session counts as another version and is offered as it is saved now.
- **FR-003 - Confirmation**: Before a replay, a short confirmation MUST say how many
  turns are replayed and on which version, and that the replay is stored like any
  text test. The notices of #347 about the chosen version MUST appear here too.
- **FR-004 - Replay**: A replay MUST be one new text test that sends the caller's
  turns in their order, each after the previous one was answered or failed. A spoken
  turn MUST be sent as the text that was understood. Answers of the original MUST NOT
  be sent. Only one replay MUST run at a time.
- **FR-005 - Limit**: At most the first 20 caller turns MUST be replayed. If there are
  more, the confirmation and the comparison MUST say so.
- **FR-006 - Progress**: A running replay MUST show which turn of how many is
  replayed, and **Stop** MUST end it. Finished turns MUST stay visible.
- **FR-007 - Comparison**: Each caller turn MUST appear once, with the agent, the
  tools and the answer of both conversations. Names MUST follow the rules of #141:
  a tester without the editor role sees "Agent" and "Tool".
- **FR-008 - Differences**: A turn MUST be marked in words when a different set of
  agents or a different set of tools took part. This applies to every role, without
  revealing a name. Differences in the text MUST NOT be marked. Unless the steps of
  both turns are complete, only the answers MUST be compared, and the turn MUST say so.
- **FR-009 - Failures**: A failed turn MUST say so in its place, isn't repeated, and
  the replay MUST go on. So MUST a turn that is too long to send. A turn that wasn't
  reached MUST say that it wasn't replayed.
- **FR-010 - Back**: **Back to session** MUST return to the session as it was, with
  its messages and its trace. An open text session MUST stay open during a replay, and
  the tester MUST be able to go on writing afterwards, within the normal limits. If it
  has ended meanwhile, it MUST be read-only and say why. While a comparison is shown,
  **New session**, **Revision** and **Voice** MUST be off and say why.
- **FR-011 - Storage**: A replay MUST be stored and visible like any other text test.
  The comparison MUST exist only on the page, and MUST be gone after a reload.
- **FR-012 - Privacy**: Logs and audit records MUST NOT contain conversation text.
- **FR-013 - Rights**: The server MUST check a replay like any other text test, with
  the same roles, versions and limits.
- **FR-014 - Use**: Everything MUST work with the keyboard and a screen reader, in
  both themes and on a narrow screen. Progress and the end MUST be announced.
- **FR-015 - Off**: Console v2 MUST stay switched off everywhere, and today's console
  MUST NOT change.

### Key Entities

- **Caller turn**: what the caller said or wrote before an answer. Several spoken
  parts without an answer between them are one turn, as in #141.
- **Replay**: one new text test with the caller turns of a session.
- **Comparison**: the original and the replay, paired by caller turn. Never stored.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A tester compares a session of six turns with another version without
  typing a message.
- **SC-002**: In all tests, every caller turn appears exactly once, also after a stop,
  a failed turn or a full runtime.
- **SC-003**: Every turn with another agent or other tools is marked, and no turn is
  marked only because its text differs.
- **SC-004**: Every attempt in the tests to replay on another person's draft is refused.
- **SC-005**: No log or audit record of a replay contains conversation text.

## Scope

**In**: both buttons, the replay and the comparison.

**Out**: judges for a turn (#372), replaying as voice, comparing three versions,
saving a comparison, and comparing single runs of a dataset (#172).

## Assumptions

- Decided in the issue: no new endpoint, the tester's own test slot, the version
  choice of #347, and agents and tools from the timing of #141.
- Times appear as the rest of the page shows them. If #436 is merged first, its shared
  display is used.
- The issue says that a replay is stored for 30 days. The guide names 1 day as the
  setting of the environments. This feature changes neither: a replay follows the
  setting, and the page repeats the notice that it shows for text tests today.
- A tool that live doesn't allow can't run on a draft or an earlier revision (#347).
  Such a turn can be marked for that reason, and the notice in the confirmation says so.
- The greeting isn't a caller turn and isn't compared.
