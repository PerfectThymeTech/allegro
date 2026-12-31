# Feature Specification: An agent knows what the other teams do

**Feature Branch**: `copilot/fix-agent-order-handling`

**Issue**: #672

**Created**: 2026-12-31

**Status**: Draft

**Input**: [An agent doesn't know what other teams do, so a caller who changes the topic gets stuck](https://github.com/PerfectThymeTech/allegro/issues/672)

**Observed**: In `int`, with revision R16, a caller at Tech Desk asks where order 4711 is. Tech Desk can't
see orders and hands over to Device Repair, which can't see them either. Order Status, in the community
Billing, knows the order. All that Tech Desk is told about it is "Routing can reach: Billing".

**Expected**: Tech Desk knows that Billing also handles orders and deliveries. It hands over to Routing, and
the caller gets the answer from Order Status in the same conversation.

```sdd-scope
{
  "repair": true,
  "expected": "An agent is told what the other communities and their agents do, so a request on another topic reaches the agent that can handle it, in text and in voice.",
  "source": {
    "kind": "contract",
    "revision": "commit:cec3b28d5abb2c361cf2a81a458b760bdc7bec11",
    "reference": "specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules",
    "authority": "Merged handover contract of feature 007: before answering, an agent checks whether the request belongs to it, hands over when another destination fits better, and never guesses between destinations."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers reach an agent that they are not sent to today, and a note in the Instructions tab changes."},
    "intentChanged": {"value": "yes", "fact": "The contract of feature 007 describes Routing to an agent only by the names of the communities. Agent descriptions were meant for colleagues and Routing only."},
    "interaction": {"value": "yes", "fact": "Callers who change the topic get another agent. The note under the handover description in Agent Studio names more readers."},
    "interface": {"value": "unknown", "fact": "No request, answer or event of the service changes. Whether an agent can hand over to Routing without naming a community depends on Q1."},
    "data": {"value": "unknown", "fact": "The text comes from the published revision. Whether an unfinished handover without a named community has to be stored in a text conversation depends on Q1."},
    "access": {"value": "no", "fact": "Which agents and tools a caller can reach from an agent, directly or through Routing, stays the same."},
    "security": {"value": "no", "fact": "Every handover is still checked against the published configuration, and the receiving agent still has only its own tools."},
    "privacy": {"value": "no", "fact": "Descriptions are written by editors and hold no caller data. No new data is collected, shown or kept."},
    "breaking": {"value": "no", "fact": "Published revisions stay valid and unchanged. Existing handovers stay offered."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the old text. No stored data has to be repaired."}
  }
}
```

**Restores**: [FR-023 of `specs/007-shared-conversation-history`](../007-shared-conversation-history/spec.md)
(a request reaches the agent that should handle it).

**Changes**: the text for Routing in the
[handover contract of `specs/007-shared-conversation-history`](../007-shared-conversation-history/contracts/handover.md),
and who reads an agent's description (FR-029 there). Q1 decides whether FR-008 there, which asks an agent
to name a community, changes too.

Acceptance scenarios: new cases for each team of R16 without a connection to the others, in text and voice, for an unsure agent, for many communities and for a request that is too large, listed below.

Visual decision: only the wording of the note under the handover description in the Instructions tab. It also names the agents of other communities as readers, for every agent, including entry agents.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Change to a topic of another team (Priority: P1)

A caller at Technical Support asks for an order and gets the answer.

**Why this priority**: It is the reported fault. The caller got no help for something that the service can do.

**Independent Test**: Use the communities and arrows of R16 and look at what each agent is told about Routing.

**Acceptance Scenarios**:

1. **Given** Tech Desk is active, **When** the caller asks where an order is, in text or voice, **Then** the
   handover to Routing says what Billing and its agents do, including orders and deliveries, and the request
   can reach Order Status.
2. **Given** Device Repair is active, **When** the caller asks the same, **Then** the same holds.
3. **Given** Billing Desk or Order Status is active, **When** the caller asks about a broken device, **Then**
   the handover to Routing says what the technical community and its agents do.

---

### User Story 2 - An agent that isn't sure (Priority: P1)

A caller asks for something that the agent can't handle, and the agent can't tell which team can.

**Why this priority**: The agent guessed in the recorded call, and the caller got stuck.

**Independent Test**: Read what an agent is told to do in this case, and carry out that handover.

**Acceptance Scenarios**:

1. **Given** an agent can't handle a request and isn't sure who can, **When** it decides, **Then** it is told
   to hand over to Routing instead of refusing. How it does this depends on Q1.
2. **Given** a revision with its own copy of the platform rules, such as R16, **When** a conversation runs,
   **Then** the agent is told the same, without a change by an editor.

---

### User Story 3 - Large configurations keep working (Priority: P2)

A configuration with many communities and long descriptions still runs, with all its handovers.

**Why this priority**: The text is part of every request to the model.

**Independent Test**: Use the largest allowed configuration, and a request close to the input limit.

**Acceptance Scenarios**:

1. **Given** more descriptions than fit, **When** the text is built, **Then** it keeps its limit and still
   names every community that it names today.
2. **Given** a request that is too large only because of the new text, **When** it is sent, **Then** the new
   text is left out, today's text stays, and no handover is lost.

### Edge Cases

- An agent has no description: its name is used.
- An agent of another community is disabled: it isn't mentioned.
- A community is disabled, not routable or has no usable entry agent: it isn't mentioned, as today.
- The agent's community is connected to every other one: Routing isn't offered, as today.
- The request is still too large without the new text: then handovers are left out as today.
- A handover to another community is already running: Routing keeps its limits as today.
- The revision was published before this change: the new text appears without a new publish.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The handover to Routing MUST tell an ordinary agent what each community that it can name does,
  and what the enabled agents of that community do, in text and in voice.
- **FR-002**: The agent MUST be told to hand over to Routing also when it can't handle a request and isn't
  sure who can. How it does this depends on Q1.
- **FR-003**: The text MUST have a fixed maximum length. Every community that is named today MUST still be
  named. The length and what gives way first depend on Q2.
- **FR-004**: If a request to the model would be too large, the new text MUST be left out before any
  handover, and today's text MUST be used instead. The log MUST say so.
- **FR-005**: FR-001 to FR-004 MUST hold for revisions that are already published, also with their own
  platform rules.
- **FR-006**: Who may reach whom MUST NOT change, directly or through Routing. Every handover MUST pass
  the same checks and be recorded as today.
- **FR-007**: The note in the Instructions tab and the documentation MUST say that agents of other communities
  read an agent's description too.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With the communities and arrows of R16, the handover to Routing at Tech Desk names orders and
  deliveries.
- **SC-002**: For each of the 4 working agents of R16, in text and in voice, the handover to Routing says what
  the other community and its agents do: 8 of 8 cases.
- **SC-003**: With the largest allowed configuration, the text keeps its limit, and every handover that is
  offered today is still offered.
- **SC-004**: After the deployment, the recorded call "E2E 09" reaches Order Status.

## Out of scope

- New connections or arrows, and changes to existing configurations.
- What Routing itself is told, and what the voice assistant is told.
- Changes to the limits of steps, time and input size.

## Assumptions

- R16 isn't in the repository. Its communities, agents and arrows are taken from the issue and from the tests
  of #659. The tests give Billing and Order Status descriptions that mention orders and deliveries.
- Tests decide what an agent is told and which handovers work. Whether the real model chooses well is checked
  in the recorded call.
