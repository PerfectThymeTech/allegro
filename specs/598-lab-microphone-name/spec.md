# Feature Specification: The microphone button in Test Lab says what it does

**Issue**: #598

```sdd-scope
{
  "repair": true,
  "expected": "During a voice test, a screen reader names the microphone button Mute the microphone while the microphone is on and Unmute the microphone while it is off.",
  "source": {
    "kind": "spec",
    "revision": "3f9c96aeacab990b3d52a070664f01bd1283d205",
    "reference": "specs/132-test-lab-conversation/spec.md#FR-004",
    "authority": "Approved spec of the conversation in Test Lab. FR-004 defines the microphone button and the small mute control, which reflect one listening state. The name of the button says Listening also when the microphone is off."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers with a screen reader hear a different name for the button."},
    "intentChanged": {"value": "yes", "fact": "FR-004 of the approved spec of issue 132 lets the microphone button reflect the listening state. Now its name says the action, and the state comes from the status."},
    "interaction": {"value": "yes", "fact": "The accessible name of the button changes with each press, and its pressed state goes away."},
    "interface": {"value": "no", "fact": "No request, event or contract changes; the button is a part of the page only."},
    "data": {"value": "no", "fact": "Nothing is stored or sent."},
    "access": {"value": "no", "fact": "Sign-in, roles and who may test are untouched."},
    "security": {"value": "no", "fact": "No permission, secret or trust boundary changes; the names are fixed texts."},
    "privacy": {"value": "no", "fact": "When sound is captured stays exactly as it is."},
    "breaking": {"value": "no", "fact": "Only the name and the pressed state of one button in Test Lab change; clicks and the Space key do the same as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous name."}
  }
}
```

**Feature Branch**: `copilot/bugfix-microphone-button-status`

**Created**: 2026-12-30

**Restores**: FR-004 of `specs/132-test-lab-conversation`: the button follows whether the
microphone is on. It changes how: the name says the action instead of the state

**Status**: Draft

**Input**: "[Bug]: The microphone button in Test Lab says Listening to a screen reader, also when it is muted"

## What was observed

- During a voice test, the large microphone button is named "Listening" all the
  time. The status next to it says "Muted" or "Checking" at the same moment.
- "Listening" is a state, so the name doesn't say what a press does.
- The button also tells a screen reader that it is "pressed" while the microphone
  is on. With a name that says the action, this would be misleading: "Unmute the
  microphone, not pressed".
- A voice test has a second, small control for the same microphone, "Mute microphone".
  Its name never changes, and it is "pressed" while the microphone is off.

## Clarifications

### Session 2026-12-30

- Q: Should the small control "Mute microphone" stay as it is for a screen reader? → A: Yes. A fixed name together with "pressed" is right in every state. This issue changes only the large button. (Q1, covers FR-003; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/607#issuecomment-8216148766))

In the same comment, the maintainer asked to keep the change small and to touch only the name of the
button and its tests, because #603 changes the playback in Test Lab at the same time.

## User Scenarios & Testing *(mandatory)*

Acceptance scenarios: the scenarios of User Story 1 are the new cases for the changed intent.

### User Story 1 - Know what the button does (Priority: P3)

A tester with a screen reader moves to the microphone button during a voice test
and hears what a press will do.

**Why this priority**: The test works, but the wrong name contradicts the status.

**Independent Test**: Start a voice test, read the name of the button, mute, and
read it again.

**Acceptance Scenarios**:

1. **Given** a voice test is running, **When** the microphone is on, **Then** the
   button is named "Mute the microphone".
2. **Given** a voice test is running, **When** the microphone is off, **Then** the
   button is named "Unmute the microphone".
3. **Given** the status says "Checking" or "Speaking", **When** the tester reads the
   button, **Then** its name still follows only the microphone.
4. **Given** a voice test is running, **When** the tester reads the button, **Then** it
   reports no state of its own. The status and its announcements do.

### Edge Cases

- **Other ways to mute**: the small control and the Space key change the name of the
  button in the same way as a press of the button.
- **Before and after a test**, and while it connects or stops: the button is named
  "Start voice", as today.
- **Next voice test after a muted one**: the microphone is on, so the button says "Mute the
  microphone".

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Name**: While a voice test is running, the microphone button MUST be named
  "Mute the microphone" when the microphone is on and "Unmute the microphone" when
  it is off, whichever control changed it. Otherwise it stays "Start voice".
- **FR-002 No state**: The microphone button MUST NOT report a state to a screen reader,
  neither in its name nor as "pressed".
- **FR-003 Small control**: The small control MUST keep its fixed name "Mute microphone" and
  MUST stay "pressed" while the microphone is off and not "pressed" while it is on.
- **FR-004 Unchanged**: The look of both controls in each state, what they do, the keys,
  the focus, the status and its announcements MUST stay as they are.
- **FR-005 Documentation**: The maintained documentation MUST name the button's two
  actions.

### Visual design

Visual decision: nothing visible changes. The button keeps its icon, and its colors still
show whether the microphone is on.

Diagram decision: not required

The state diagram of the voice status stays valid, because the status doesn't change.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In one voice test that mutes and unmutes with each of the three ways (button,
  small control, Space), the name of the button is right after every change.
- **SC-002**: At no moment of that test does the button report "Listening" or a pressed state.
- **SC-003**: The existing checks of the look, the status and its announcements pass
  unchanged, and the page still meets WCAG 2.2 AA.

## Assumptions

- The names are the examples of the issue.
- Only Test Lab changes. The previous test page has no such button.
- FR-002 belongs to the small change that the maintainer asked for: the issue wants the state only
  from the status, and "Unmute the microphone, not pressed" would contradict itself.

**Out of scope**: the status and its announcements (#585), the playback (#603), "Mute replies", and
removing one of the two microphone controls.
