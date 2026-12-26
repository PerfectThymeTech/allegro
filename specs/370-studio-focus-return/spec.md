# Feature Specification: Focus returns to the card when the Studio inspector closes

**Issue**: [#370](https://github.com/PerfectThymeTech/allegro/issues/370)

**Observed behavior**: A keyboard user opens an agent in Agent Studio, edits it
and closes the inspector. Now and then nothing has the focus afterwards, and the
user has to start again at the top of the page.

**Expected behavior**: When the inspector closes, the control that opened it has
the focus, however busy the browser is.

```sdd-scope
{
  "repair": true,
  "expected": "When the Studio inspector closes, the card that opened it is visible and has the keyboard focus, even if new canvas data arrives at that moment.",
  "source": {
    "kind": "spec",
    "revision": "9f21e7e984c511767f87524d8eb12127dd92c76d",
    "reference": "specs/136-agent-studio-canvas/spec.md#FR-007",
    "authority": "Approved and merged spec of issue 136: the inspector returns focus to the control that opened it. Its FR-006 and SC-003 ask for the same keyboard journey at desktop size."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only how the canvas takes over new data in the browser changes; the result is the approved one."},
    "intentChanged": {"value": "no", "fact": "Spec 136 and issue 370 already require the focus to return."},
    "interaction": {"value": "no", "fact": "Controls, keys, texts and layout stay the same; an approved focus return stops failing."},
    "interface": {"value": "no", "fact": "No API, event, component property or contract changes."},
    "data": {"value": "no", "fact": "No stored field or format changes; sizes measured by the browser stay in its memory."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "No trust boundary, input or validation changes."},
    "privacy": {"value": "no", "fact": "Nothing is newly kept, sent or logged."},
    "breaking": {"value": "no", "fact": "Both canvases accept the same data and behave as documented."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-studio-keyboard-test-issue`

**Created**: 2026-12-26

**Status**: Draft

**Input**: "[Bug]: Studio keyboard test sometimes fails"

**Restores**: FR-007 of [`specs/136-agent-studio-canvas`](../136-agent-studio-canvas/spec.md)
and the keyboard journey of its FR-006 and SC-003.

## User Scenarios & Testing

### User Story 1 - Close the inspector and carry on (Priority: P1)

As a keyboard user, when I close the inspector, I want to be back on the card I
opened, so that I can carry on from there.

**Independent Test**: Hold back the browser's size measurements, close the
inspector and check which element has the focus.

**Acceptance Scenarios**:

1. **Given** an agent opened by keyboard in a 1440 pixel wide window, **When**
   the user closes the inspector and new canvas data arrives that the browser
   has not measured yet, **Then** the agent's card is visible and has the focus.
2. **Given** the same in an 800 pixel wide window, where the inspector is a
   drawer, **When** the user closes it, **Then** the result is the same.

## Requirements

### Functional Requirements

- **FR-001**: When the inspector closes, the focus MUST return to the card that
  opened it and stay there, even if new canvas data arrives at that moment.
- **FR-002**: Cards that are already shown on the canvas MUST stay visible while
  new data for them arrives.

## Success Criteria

### Measurable Outcomes

- **SC-001**: A test that forces the moment fails every time before the
  correction and passes every time after it, at both widths.
- **SC-002**: `test_editing_with_the_keyboard_only`, unchanged, passes in 20
  consecutive runs of its four cases with all processors busy.
- **SC-003**: All existing browser tests of Agent Studio and the configuration
  editor pass unchanged.

## Assumptions

- The canvas of the configuration editor shares the code that takes over new
  data, so it gets the same correction. Nothing else about it changes.
- Out of scope: new design, page text or diagrams, retries, fixed delays,
  changes to existing tests, and the browser tests of #326 and #331.
