# Feature Specification: Test Lab says what is going on in a voice test

**Issue**: #585

```sdd-scope
{
  "repair": true,
  "expected": "During a voice test, one small status next to the microphone says Listening, Hearing you, Checking, Speaking or Muted, whichever is true now.",
  "source": {
    "kind": "spec",
    "revision": "6e9c1771d842b0a99df8e1d9be18dd99bc6af919",
    "reference": "specs/132-test-lab-conversation/spec.md#FR-004",
    "authority": "Approved spec of Test Lab. FR-004 says that the microphone and its mute reflect one listening state. The text says listening also when that is not true. The other four states go beyond FR-004."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers see and hear a different status during a voice test."},
    "intentChanged": {"value": "yes", "fact": "The approved spec of issue 132 asks for one listening state only; the five states, the seconds and the level are new."},
    "interaction": {"value": "yes", "fact": "The status text, its small level display and the screen reader announcements change."},
    "interface": {"value": "yes", "fact": "The voice connection gets one small event for the start and the end of a request, only for a client that asks for it (Q1)."},
    "data": {"value": "no", "fact": "The status and the level live in the open page only; nothing is stored."},
    "access": {"value": "no", "fact": "Sign-in, roles and who may test are untouched."},
    "security": {"value": "no", "fact": "No permission, secret or trust boundary changes; the new event is checked like the existing ones."},
    "privacy": {"value": "no", "fact": "The level is computed in the browser from sound that the page already handles, and is not sent, stored or logged."},
    "breaking": {"value": "no", "fact": "Other clients of the voice connection must keep working unchanged (FR-009)."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous text."}
  }
}
```

**Feature Branch**: `copilot/fix-test-lab-listening-status`

**Created**: 2026-12-30

**Restores**: FR-004 of `specs/132-test-lab-conversation`, and extends it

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
  So the service has to tell the page (FR-012).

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
4. **Given** the microphone is off, **When** a request is open or the voice is heard,
   **Then** the status says "Checking 7 s, muted" or "Speaking, muted".
5. **Given** the voice is heard, **When** the caller speaks too, **Then** the status
   says "Speaking" until the voice's sound ends, and then "Hearing you".

### User Story 3 - Follow the call without seeing or without motion (Priority: P3)

A tester with a screen reader hears the changes that matter. A tester who asked
for reduced motion gets the same words without movement.

**Why this priority**: The status must not disturb the call it describes.

**Independent Test**: Go through all states with reduced motion and read the
announcements.

**Acceptance Scenarios**:

1. **Given** the status counts seconds or the level moves, **Then** a screen
   reader announces neither.
2. **Given** a request is handed over, **Then** a screen reader says "Checking" once,
   also when a remark interrupts the wait.
3. **Given** the tester turns the microphone off or on, **Then** a screen reader says
   "Muted" or "Listening".
4. **Given** reduced motion is on, **Then** nothing moves and every state can
   still be told apart by its words.

### Edge Cases

- **Short pauses and noise**: the status doesn't flicker at pauses between the words
  of the caller or the voice, or at quiet background noise.
- **Silence from the voice**: the service sends the voice's sound for the whole call,
  also when it is silent. Silence isn't "Speaking".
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
  "Speaking" or "Muted". While the microphone is off, "Checking" and "Speaking" stay
  and are followed by "muted". It replaces "Listening… speak now".
- **FR-002 Meaning**: "Hearing you" MUST mean that the caller speaks, "Speaking"
  that the voice's sound plays, "Checking" that a request is with the agents, "Muted"
  that the microphone is off, and "Listening" that none of these is true. If several
  are true, the first in this order counts: Speaking, Hearing you, Checking, Muted.
- **FR-003 Quick**: The status MUST change within 200 ms after the page can hear
  or is told the change. Leaving "Hearing you" or "Speaking" may take up to
  600 ms, so that a short pause between words doesn't end it. "Checking" may stay for
  up to 1.5 seconds after the end of a request, so that "Listening" doesn't flash before
  the answer is heard. It ends sooner when someone speaks.
- **FR-004 Seconds**: "Checking" MUST show whole seconds once the request is open
  for more than 3 seconds, counted from its start, also after a remark.
- **FR-005 Level**: While the microphone is on and the status says "Listening" or
  "Hearing you", a small level MUST move with the microphone.
- **FR-006 Look**: The status MUST be readable in light and dark, take one line,
  not move the controls around it when it changes, and not rely on color alone.
  With reduced motion, nothing in it moves.
- **FR-007 Screen reader**: Only these changes MUST be announced, politely:
  "Checking" once per request, "Muted" when the microphone goes off, and "Listening"
  when it goes on, also during a request. Seconds, level, "Speaking" and "Hearing you" MUST NOT be announced.
- **FR-008 No new request**: The status MUST NOT cause a new request to the server.
- **FR-009 Others unchanged**: Text tests, the previous test page and other clients
  of the voice connection MUST behave as before.
- **FR-010 Nothing kept**: The level and the status MUST NOT be stored, sent or
  logged.
- **FR-011 Documentation**: The maintained documentation MUST describe the states,
  the new event and the order of deployment.
- **FR-012 Start and end of a request**: The service MUST tell a client that asks for
  it when a request is accepted and when none is open any more. The message MUST NOT
  hold words of the call or details of the request. A client that doesn't ask gets
  nothing new.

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
"Muted". In "Checking" and "Speaking" they change calmly for less than 5 seconds,
then rest, and don't show the microphone. Not chosen: a moving ring around the microphone (large, restless and
close to the button's focus ring) and the word alone (it can't show that the
microphone picks up sound).

Diagram decision: required. A state diagram in the plan shows which signal leads
from one status to the next, because several signals overlap.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: One browser test goes through all five states in one voice test and
  finds the right word each time, within the time that FR-003 allows.
- **SC-002**: In that test, a request that stays open for more than 3 seconds
  shows its seconds, and they continue after a spoken remark.
- **SC-003**: The status meets WCAG 2.2 AA contrast in light and dark, and nothing
  moves with reduced motion.
- **SC-004**: In that test, the screen reader text never holds seconds and changes
  only for the announcements in FR-007.
- **SC-005**: The existing tests of text tests, the previous test page and the voice
  connection pass unchanged, except where they check the replaced text.
- **SC-006**: In a test of the service, a client that asks gets one start and one end
  for a request that is answered, has failed or was cancelled, and a client that
  doesn't ask gets neither.

## Assumptions

- Only Test Lab changes. The previous test page keeps "Active" and "Muted".
- "Hearing you" follows the microphone's level, because the caller's words arrive
  too late. A loud noise can therefore show it for a moment. The plan sets the level
  and the pause.
- Before the microphone is on, the existing connection messages stay as they are.

Acceptance scenarios: User Stories 1 to 3 above are the scenarios for the changed intent.

## Clarifications

### Session 2026-12-30

Answers by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/591#issuecomment-8206855405) to presentation `P585-1`.

- Q1 (FR-002, FR-004, FR-009, FR-012): How does Test Lab learn that the agents work
  on a request? → The service sends one small event at its start and its end, without
  words of the call and only to a client that asks. It is sent where a request is accepted and
  where it ends. The progress reports and the wait remarks stay as they are, because
  #582 changes them at the same time.
- Q2 (FR-001, FR-002): What does the status say while the microphone is off during an
  answer? → "Checking" or "Speaking" stays, followed by "muted". "Muted" alone shows
  when nothing else goes on.
- Q3 (FR-002, FR-003): What does it say when both speak? → "Speaking" until the voice's
  sound ends, then "Hearing you".
- Q4 (FR-007): What does a screen reader announce? → "Checking" once per request,
  "Muted", and "Listening" when the microphone goes on. Not "Speaking" or "Hearing you".
- Q5 (FR-007): What is announced when the tester turns the microphone on while a request
  is open? → "Listening", as in Q4. The visible status stays "Checking" and only loses
  "muted" (agent decision Q5).
- Q6 (FR-003): Does a short pause between the words of the voice end "Speaking"? → No, it
  stays for up to 600 ms, like "Hearing you" (agent decision Q6).
- Q7 (Visual design): How long do the bars move in "Checking" and "Speaking"? → Less than
  5 seconds each time, then they rest. The seconds show that the call goes on (agent decision Q7).
- Q8 (FR-003): The end of a request can reach the page just before the answer is heard.
  What shows in between? → "Checking" stays for up to 1.5 seconds, or until someone speaks. In the calls
  of run 20 and 21 the answer was heard 0.4 to 1.3 seconds after the end. Decided by
  [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/591#issuecomment-8207426497),
  instead of the 600 ms of the agent.
- Visual (Visual design): the three bars and the word are confirmed.
