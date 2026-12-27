# Feature Specification: Console v2 · Judges: let a judge that uses a model block a release

**Feature Branch**: `copilot/feature-console-v2-judges-block-release`

**Issue**: [#460](https://github.com/PerfectThymeTech/allegro/issues/460) · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-27

**Status**: Draft

**Observed**: Only the two rules without a model can block a release. A judge
that uses a model needs 30 conversations rated by people first (#157), which one
person working alone doesn't do.

**Expected**: An editor decides it directly and is told, before and after, that
nobody has compared this judge with people.

```sdd-scope
{
  "repair": false,
  "expected": "An editor can let a judge that uses a model block a release after a confirmation, and everyone who sees that judge also sees that nobody has compared it with people.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see the change on the Judges page."},
    "intentChanged": {"value": "yes", "fact": "Spec 131 FR-008 and SC-002 forbid this; issue #460 allows it."},
    "interaction": {"value": "yes", "fact": "The switch works for these judges, asks first, and a note is added."},
    "interface": {"value": "no", "fact": "No API, message or contract changes; the server only stops refusing one value."},
    "data": {"value": "no", "fact": "No stored field or format changes, and nothing new is stored."},
    "access": {"value": "no", "fact": "Editors change judges and testers only read, as before."},
    "security": {"value": "no", "fact": "The editor check on the server stays."},
    "privacy": {"value": "no", "fact": "No new data is read, stored, sent or logged."},
    "breaking": {"value": "no", "fact": "Stored judges stay as they are and stay advisory until an editor decides otherwise."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "The switch can be turned off again at any time."}
  }
}
```

Acceptance scenarios: switch on and confirm, then save; cancel the confirmation; threshold; switch off without a question; note on the page and in the list; new judge is advisory; tester only reads and is refused.

Visual decision: the existing switch, chips and confirmation of the Judges page. The chip "Not checked against people" stands next to the chip **Gate**, in the list and at the top of the judge (agent decision; the issue asks for no new element).

Diagram decision: not required

## User Story 1 - Let a judge that uses a model block a release (Priority: P2)

As an editor, I let a judge that I have tried and trust block a release, and I
see at a glance which of these judges nobody has compared with people.

**Independent test**: Switch it on for "Task success", confirm, save and reload.

1. **Given** a judge that uses a model, **When** an editor switches on **Can
   block a release**, **Then** a confirmation says that nobody has compared this
   judge with people, so it can be wrong and stop a good version. After the
   confirmation the switch is on, and saving works.
2. **Given** the confirmation, **When** the editor cancels it, **Then** the
   switch stays off and nothing else changes.
3. **Given** such a judge was saved with the switch on, **Then** the page and the
   list show **Gate** and "Not checked against people". The threshold works as
   for the other judges that can block.
4. **Given** the switch is on, **When** the editor switches it off, **Then**
   there is no confirmation.
5. **Given** a new judge, **Then** it starts as advisory, as today.
6. **Given** a tester, **Then** nothing can be changed, and the server refuses it too.

## Requirements

- **FR-001**: The server MUST store a judge that uses a model with the gate on,
  if an editor saves it. It MUST refuse a tester.
- **FR-002**: The page MUST ask for confirmation each time an editor switches
  the gate on for such a judge, with the text of scenario 1. Cancelling MUST
  leave the gate off. Switching off, and judges without a model, need no
  confirmation. Afterwards the keyboard focus is on the switch.
- **FR-003**: The page and the list MUST show "Not checked against people" with
  **Gate** for every judge that uses a model and can block, to editors and
  testers. As today, **Gate** shows what is stored, not an unsaved change. For
  an editor, an explanation next to the switch replaces today's text that such
  a judge can't block, whether the switch is on or off.
- **FR-004**: The threshold MUST work for these judges as for the others.
- **FR-005**: The confirmation and the notes MUST work with the keyboard, in
  both themes and at a width of 320 px.

## Success Criteria

- **SC-001**: An editor saves such a judge as a gate and finds it unchanged
  after a reload, using only the keyboard.
- **SC-002**: No such judge that can block is shown without the note.

## Assumptions

- This replaces the last sentence of FR-008, and SC-002, in
  [spec 131](../131-judges-library-editor/spec.md). That spec isn't edited.
- The issue says that a copy starts as advisory, "as today". The console has no
  action to copy a judge, and the issue asks for no new element. So nothing is
  built for it; every new judge starts as advisory.
- A new simulated caller starts with the judges that can block and fit it (spec
  140, Q4). This now includes such a judge once it can block.
- "Not checked against people" is true for every judge that uses a model until
  #157 measures the agreement. It is not stored.

Out of scope: rating conversations (#157), judges for audio (#155, #373), the
release gate itself (#169), and copying a judge.
