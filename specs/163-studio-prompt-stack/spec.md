# Feature Specification: Console v2 · Agent Studio prompt stack and standard system

**Feature Branch**: `copilot/feature-console-v2-prompt-stack`

**Issue**: #163 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-26

**Status**: Draft

**Observed**: The Instructions tab of the v2 inspector shows the agent's prompt,
two additions and a description as separate text fields. An editor can't tell
what text the agent really receives, how long it is, or which parts are set in
Channels.

**Expected**: The tab shows every layer the agent receives, in order, for voice
or for text, with sizes, the total and a preview. A bar under the canvas shows
what applies to every agent and opens it in Channels.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 Studio, the Instructions tab shows the ordered layers, sizes, total and full preview of what an agent receives in voice and in text, and a bar under the canvas shows the standard system and opens it in Channels.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #163 changes the tab and the page that editors use."},
    "intentChanged": {"value": "yes", "fact": "Separate fields become a stack with shared layers, a total and a preview, and the page gains a bar."},
    "interaction": {"value": "yes", "fact": "New Voice/Text switch, layers that open in place, preview dialog and links to Channels."},
    "interface": {"value": "no", "fact": "Uses the configuration the Studio already loads and the existing service status; no endpoint or stored format changes."},
    "data": {"value": "no", "fact": "Edits the existing prompt, voice and text addition and description fields; no schema or stored value changes."},
    "access": {"value": "no", "fact": "The editor role that already guards the Studio and Channels guards these texts too, checked on the server."},
    "security": {"value": "no", "fact": "Same sign-in, session boundary and service identity as the Studio today."},
    "privacy": {"value": "no", "fact": "Shows configuration texts that editors can already read in Channels and the Studio; no caller data, and no logging of the texts."},
    "breaking": {"value": "no", "fact": "Today's page keeps its fields, and limits and publishing rules do not change."},
    "destructive": {"value": "no", "fact": "Remove and Restore default change only the draft, as clearing a field and restoring do today."},
    "irreversible": {"value": "no", "fact": "The v2 shell is off by default and the tab and bar can be removed without data changes."}
  }
}
```

Acceptance scenarios: layers, order and sizes for each kind of agent in voice and text; editing, adding and removing in place; over the limit; preview equal to the composed text; bar with a known and an unknown model; keyboard, denied and legacy-page cases.

## Clarifications

### Session 2026-12-26

Copilot decided these answers (P163-C1) and the notes for the plan under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
and they were posted from @marvinbuss's account. They are not his personal
decisions.

- Q: In which order does the Instructions tab read? → A: Name and community, the Voice/Text switch, the stack with its total, the handover description, then the two buttons. The standard system bar is under the canvas ([Q1](https://github.com/PerfectThymeTech/allegro/pull/407#issuecomment-8104049412)).
- Q: Does this feature need its own diagram? → A: No. Update the text of the two guides ([Q2](https://github.com/PerfectThymeTech/allegro/pull/407#issuecomment-8104049412)).
- Q: Does the tab also warn when only the mode that isn't selected is over the limit? → A: Yes, and it names the mode. Publishing is refused if either mode is too long ([Q3](https://github.com/PerfectThymeTech/allegro/pull/407#issuecomment-8104049412)).
- Q: What must the stack match? → A: Exactly what the runtime puts together: same text, order and length count, from one shared rule that a test compares with the runtime. Counting sends no request for each key press ([notes for the plan](https://github.com/PerfectThymeTech/allegro/pull/407#issuecomment-8104049412)).
- Q: Does an addition show that it is new or changed? → A: Yes, "New" or "Changed" compared with the loaded version, on the addition only (agent decision Q4).
- Q: What happens when the prompt or an addition is over its own limit? → A: As today: the text stays in the draft and counts, and publishing is refused. Its size says that it is over the limit (agent decision Q5).

Visual decision: One stack at a time under a Voice/Text switch, with the standard system bar under the canvas (P163-C1 Q1 A, [answer](https://github.com/PerfectThymeTech/allegro/pull/407#issuecomment-8104049412)). Reading order: name and community, Voice/Text switch, layers, total and warnings, handover description, Preview full prompt, Try in Test Lab.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what an agent receives (Priority: P1)

An editor selects an agent and sees, in order, every text it receives in voice
or in text, and where each one is set.

**Independent Test**: Select an ordinary, an entry and a pre-defined agent and
compare both stacks with the text the agent receives.

1. **Given** the Instructions tab, **When** the editor selects **Voice** or
   **Text**, **Then** the stack shows that mode, and the choice stays when
   another agent is selected.
2. **Given** a stack, **Then** it lists in order: platform rules and global
   prompt (locked, "set in Channels", with a link there), the agent prompt, and
   the addition for that mode. Each layer shows its size; an empty one says
   "empty".
3. **Given** the voice stack, **Then** a locked layer above it shows the
   instructions of the voice frontend and says that it speaks with the caller,
   passes each request to the agent, and never sees the agent's texts.
4. **Given** **Announce agent changes** is on, **Then** the rule it adds counts
   as part of the platform rules.

### User Story 2 - Edit the agent's own texts in place (Priority: P1)

An editor opens the prompt or an addition in the stack and changes it there.

**Independent Test**: With the keyboard only, edit a prompt, add and remove an
addition, and restore a pre-defined agent's default.

1. **Given** the agent prompt or an addition, **When** it is opened, **Then** it
   can be edited in place, with its size and limit.
2. **Given** no addition, **When** the editor uses **Add**, **Then** an empty
   one opens. **When** the editor uses **Remove**, **Then** it is cleared.
3. **Given** a pre-defined agent, **Then** **Restore default** works as today
   and there is no handover description.
4. **Given** an ordinary agent, **Then** **Handover description** says that
   colleagues in the same community read it. **Given** an entry agent, **Then**
   it also says that Routing and other communities read the community's routing
   description.

### User Story 3 - Check the length and the full text (Priority: P1)

An editor sees how long the full instructions are and reads them as the agent
receives them.

**Independent Test**: Take an agent over the limit and back, and compare the
preview with the composed text in both modes.

1. **Given** a stack, **Then** the total is shown as the agent receives it, for
   example "3,130 of 36,864 bytes".
2. **Given** a total over the limit in either mode, **Then** the tab names the
   mode and says that publishing will be refused, also when the other mode is
   selected.
3. **Given** **Preview full prompt**, **Then** a dialog shows the full text for
   the selected mode, read-only, with **Copy**.
4. **Given** **Try in Test Lab**, **Then** the Test Lab opens. Without the
   tester role the button is disabled and says why.

### User Story 4 - See the standard system (Priority: P2)

An editor sees under the canvas what applies to every agent and opens it in
Channels.

**Independent Test**: Open the Studio with the voice service reachable and
unreachable, and use both parts of the bar.

1. **Given** the Studio page, **Then** the bar shows the standard system for
   voice (model and voice) and for text. Each part opens its section in Channels.
2. **Given** the model can't be read, **Then** the bar says "model unknown" and
   still opens Channels.

### Edge Cases

- A user without the editor role gets none of these texts and no preview, also
  when the role ends while the page is open.
- The total can be larger than the sum of the layers, because blank lines
  separate them. It is never calculated from the layer sizes.
- A layer with only spaces or line breaks is left out of what the agent
  receives, so it counts as empty.
- A prompt, addition or description over its own limit stays in the draft and
  counts towards the total. Its size says so, because publishing refuses it.
- An edit that is refused leaves the last accepted text in the total and the
  preview, and shows today's message.
- The voice frontend's instructions are not part of the agent's total or preview.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Mode**: Offer a **Voice** / **Text** switch below name and community
  and keep the choice when another agent is selected.
- **FR-002 Layers**: Show the layers of the selected mode in the order the agent
  receives them, each with its size as text or "empty". Shared layers are
  read-only here, say "set in Channels" and lead there.
- **FR-003 Voice frontend**: Show its instructions as a locked layer above the
  voice stack, with an explanation of its role, outside the agent's total.
- **FR-004 Editing**: Open the prompt and the addition in place with size and
  limit, and say when a text is over its own limit. Offer **Add** and **Remove** for the addition and **Restore default**
  for pre-defined agents. An addition that differs from the loaded version is
  marked "New" or "Changed". Use today's rules and limits only.
- **FR-005 Total**: Take the layers, the total and the preview from the one
  composition that publishing checks and that matches the runtime, including
  unsaved edits. Counting sends no request for each key press. If either mode is
  over the limit, name it and say that publishing will be refused.
- **FR-006 Preview**: Show the full text of the selected mode read-only, with
  **Copy**.
- **FR-007 Test Lab**: Open the Test Lab from the tab, or say why it isn't
  available.
- **FR-008 Handover description**: Rename today's description field and say who
  reads it. Leave it out for pre-defined agents.
- **FR-009 Standard system bar**: Show model and voice for voice, and the shared
  texts' sizes for text. Open the matching Channels section from each part. Say
  "model unknown" when the model can't be read.
- **FR-010 Access**: Check the editor role on the server for every read and
  change. Never write these texts to logs.
- **FR-011 Accessibility**: Everything works by keyboard and in both themes,
  also in the narrow drawer, and meets WCAG 2.2 AA.
- **FR-012 Only in v2**: Today's page keeps its fields.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For every kind of agent in both modes, the preview and the total
  equal the text that publishing checks and that the runtime gives the agent.
- **SC-002**: The tab reports a mode as over the limit exactly when publishing
  would refuse the agent's composed text for that mode, whichever is selected.
- **SC-003**: No response to a user without the editor role, and no log entry,
  contains these texts.
- **SC-004**: One keyboard-only journey (switch mode, edit, add and remove an
  addition, preview, open Channels) passes in both themes and in the narrow
  drawer.

## Assumptions

- #150 (inspector tabs) and #137 (Channels) are already in the code.
- Shared layers show the version the Studio has loaded. With saved personal
  drafts, that includes the editor's own saved Channels changes. Unsaved edits
  on the Channels page don't show.
- There is no separate "almost full" warning, because the issue rules out new
  limits. The size next to the limit shows how much is left.
- The Test Lab runs the published version, as it does today. Testing a draft is
  #142.
- Out of scope, with owners: editing the shared texts, voice and timing (#137),
  header, other tabs and history (#150), Handovers and Tools tabs (#164, #165),
  draft storage (#129), and marks for single changed lines.
