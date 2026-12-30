# Feature Specification: Test Lab says what is going on in a voice test

**Issue**: #585

```sdd-scope
{
  "repair": true,
  "expected": "During a voice test, one small status next to the microphone says Listening, Hearing you, Checking, Speaking or Muted, whichever is true now.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers see and hear a different status during a voice test."},
    "intentChanged": {"value": "yes", "fact": "The approved spec of issue 132 asks for one listening state only; the five states, the seconds and the level are new."},
    "interaction": {"value": "yes", "fact": "The status text, its small level display and the screen reader announcements change."},
    "interface": {"value": "unknown", "fact": "The page is not told when a request starts or ends. Question Q1 decides whether the voice connection gets one small new event."},
    "data": {"value": "no", "fact": "The status and the level live in the open page only; nothing is stored."},
    "access": {"value": "no", "fact": "Sign-in, roles and who may test are untouched."},
    "security": {"value": "no", "fact": "No permission, secret or trust boundary changes; a new event would be checked like the existing ones."},
    "privacy": {"value": "no", "fact": "The level is computed in the browser from sound that the page already handles, and is not sent, stored or logged."},
    "breaking": {"value": "no", "fact": "Other clients of the voice connection must keep working unchanged (FR-009)."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous text."}
  }
}
```

**Feature Branch**: `copilot/fix-test-lab-listening-status`

**Created**: 2026-12-30

**Status**: Draft

**Input**: "[Bug]: Test Lab always says Listening, also while the agents work or speak"

## What was observed

- During a voice test the page says "Listening… speak now" from the moment the
  microphone is on. Only muting changes it. Someone who waits several seconds
  can't see whether they were heard or whether the call hangs.
- **What the page already knows:** how loud the microphone is, when the voice is
  heard, whether the microphone is muted, and the words of both sides. The words
  of the caller can arrive after the agents have started, too late for a
  quick status.
- **What the page doesn't know:** when the agents start and finish a request.
  The issue assumes that the page gets this, but the service doesn't send it. An
  agent can report progress, but it doesn't have to, and the report comes later.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See that the request is being worked on (Priority: P1)

A tester asks something that takes the agents several seconds. The status
changes from "Hearing you" to "Checking" and then counts the seconds.

**Why this priority**: The wait is where a tester can't tell work from a fault.

**Independent Test**: Ask one question with a slow answer and watch the status.

**Acceptance Scenarios**:

1. **Given** a voice test in which nobody speaks, **When** the tester speaks,
   **Then** the status says "Hearing you".
2. **Given** a request was handed to the agents, **When** nobody speaks, **Then**
   the status says "Checking", and after more than 3 seconds also the seconds.
3. **Given** the status says "Checking", **When** the voice says a short remark
   such as "one moment", **Then** it says "Speaking" and afterwards "Checking"
   again, with the seconds counted from the start of the request.
4. **Given** the request is answered, has failed or was cancelled, **When** nobody
   speaks any more, **Then** the status says "Listening".

### User Story 2 - Know when to speak (Priority: P2)

A tester sees whether the voice is speaking, the page is listening or the
microphone is off, and sees the level move with their own voice.

**Why this priority**: It avoids talking into a muted microphone.

**Independent Test**: Start a voice test, let the voice speak, speak, and mute.

**Acceptance Scenarios**:

1. **Given** the voice is heard, **Then** the status says "Speaking" until its
   sound ends.
2. **Given** nobody speaks and no request is open, **Then** the status says
   "Listening" and the level moves with the microphone.
3. **Given** nobody speaks and no request is open, **When** the tester mutes the
   microphone, **Then** the status says "Muted" and the level is still.

### User Story 3 - Follow the call without seeing or without motion (Priority: P3)

A tester with a screen reader hears the changes that matter. A tester who asked
for reduced motion gets the same words without movement.

**Why this priority**: The status must not disturb the call it describes.

**Independent Test**: Go through all states with reduced motion and read the
announcements.

**Acceptance Scenarios**:

1. **Given** the status counts seconds or the level moves, **Then** a screen
   reader announces neither.
2. **Given** reduced motion is on, **Then** nothing moves and every state can
   still be told apart by its words.

### Edge Cases

- **Short pauses and noise**: the status doesn't flicker between "Listening" and
  "Hearing you" at pauses between words or at quiet background noise.
- **New request during an open one**: "Checking" stays, and the seconds count from
  the newest request.
- **End, failure or lost connection**: the status goes away with the voice test.
  The existing messages say what happened.
- **Handover to another agent**: an open request stays "Checking".
- **Replies muted by the tester**: the status still says "Speaking" while the voice
  answers, because the call is still busy with the answer.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 One status**: During a voice test, Test Lab MUST show exactly one
  status next to the microphone: "Listening", "Hearing you", "Checking",
  "Speaking" or "Muted". It replaces "Listening… speak now".
- **FR-002 Meaning**: "Hearing you" MUST mean that the caller speaks, "Speaking"
  that the voice's sound plays, "Checking" that a request is with the agents and
  nobody speaks, and "Listening" that none of these is true.
- **FR-003 Quick**: The status MUST change within 200 ms after the page can hear
  or is told the change. Leaving "Hearing you" may take longer, so that a short
  pause between words doesn't end it.
- **FR-004 Seconds**: "Checking" MUST show whole seconds once the request is open
  for more than 3 seconds, counted from its start, also after a remark.
- **FR-005 Level**: While the microphone is on and the status says "Listening" or
  "Hearing you", a small level MUST move with the microphone.
- **FR-006 Look**: The status MUST be readable in light and dark, take one line,
  not move the controls around it when it changes, and not rely on color alone.
  With reduced motion, nothing in it moves.
- **FR-007 Screen reader**: Seconds and level MUST NOT be announced. Which state
  changes are announced is question Q4.
- **FR-008 No new request**: The status MUST NOT cause a new request to the server.
- **FR-009 Others unchanged**: Text tests, the previous test page and other clients
  of the voice connection MUST behave as before.
- **FR-010 Nothing kept**: The level and the status MUST NOT be stored, sent or
  logged.
- **FR-011 Documentation**: The maintained documentation MUST describe the states
  and any event that is added.

### Key Entities

- **Voice status**: What is going on in the call now, one of five values.
- **Open request**: A caller's request that the agents work on, from the moment
  it is handed over until it is answered, has failed or was cancelled.

### Visual design

Visual decision: a small level of three bars and the status word, in the place
of today's text directly above the message field. The microphone button, its
colors and the mute controls stay as they are.

```text
          ▂▅▃  Checking 7 s
 ( mic )  [ Message ...                    ] [send]
```

The bars follow the microphone in "Listening" and "Hearing you" and stand still in
"Muted". In "Checking" and "Speaking" they change calmly and don't show the
microphone. Not chosen: a moving ring around the microphone (large, restless and
close to the button's focus ring) and the word alone (it can't show that the
microphone picks up sound).

Diagram decision: required. A state diagram in the plan shows which signal leads
from one status to the next, because several signals overlap.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: One browser test goes through all five states in one voice test and
  finds the right word each time, within 200 ms of the signal.
- **SC-002**: In that test, a request that stays open for more than 3 seconds
  shows its seconds, and they continue after a spoken remark.
- **SC-003**: The status meets WCAG 2.2 AA contrast in light and dark, and nothing
  moves with reduced motion.
- **SC-004**: In that test, the screen reader text never holds seconds and changes
  only for the announcements agreed in Q4.
- **SC-005**: The existing tests of text tests, the previous test page and the voice
  connection pass unchanged, except where they check the replaced text.

## Assumptions

- Only Test Lab changes. The previous test page keeps "Active" and "Muted".
- "Hearing you" follows the microphone's level, because the caller's words arrive
  too late. A loud noise can therefore show it for a moment. The plan sets the level
  and the pause.
- Before the microphone is on, the existing connection messages stay as they are.

Acceptance scenarios: User Stories 1 to 3 above are the scenarios for the changed intent.

## Clarifications

The first round is open in [questions.md](questions.md).
