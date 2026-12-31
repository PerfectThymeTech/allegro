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
    "interface": {"value": "no", "fact": "No request, answer or event that a client sees changes. The choice not sure exists only between the service and the model, and it isn't recorded as a community."},
    "data": {"value": "yes", "fact": "A stored text conversation keeps an unfinished handover through Routing. This existing field can now also hold the own community, which means not sure. Nothing else is stored, and published revisions stay as they are."},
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
who reads an agent's description (FR-029 there), and what an unsure agent does (FR-008 there): it no longer has
to name one community.

Acceptance scenarios: new cases for each team of R16 without a connection to the others, in text and voice, for an unsure agent, for many communities and for a request that is too large, listed below.

Visual decision: only the wording of the note under the handover description in the Instructions tab. It also names the agents of other communities as readers, for every agent, including entry agents.

Diagram decision: not required

## Clarifications

### Session 2026-12-31

- Q: What does an agent do if it can't handle a request and isn't sure which team can? (Q1) → A: Option A, as one
  more choice, "not sure", next to the names of the teams. Routing then chooses among these teams only.
  (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8255357579))
- Q: How long may the text about the other teams be, and what gives way first? (Q2) → A: Option A, at most 1,000
  characters. All teams stay named (corrected by Q12). What their agents do is shortened first, then what the teams
  do, equally for all. In R16 the whole text stays well below the limit, because every character is sent with each
  request. The change stays small: a fixed length for the descriptions of the agents is fine. (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8255357579))
- Q: Should an agent also learn what the agents of a directly connected team do? (Q3) → A: Option A. Connected
  teams get the same text with the same limit. (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8255357579))
- Q: How long is Routing limited to these teams after "not sure"? → A: As after a named team today: until it hands
  the request over, also if it asks the caller a question first, or until it has to answer in the last step.
  (agent decision Q4)
- Q: What happens to "not sure" if the request would be too large? → A: The handover is sent exactly as today, so
  without this choice as well. (agent decision Q5)
- Q: Is the description of a connected team shortened too? → A: Yes, like that of every other team. Q3 asks for the
  same text, so the earlier agent decision Q6, which kept the description at its full length, is withdrawn.
- Q: Does the shipped platform rule that asks an agent to name a community change? → A: No. Published revisions
  have their own copy, so the handover itself has to say what "not sure" is for. (agent decision Q7)
- Q: What if the names alone are longer than 1,000 characters? (Q12) → A: Option B. The text ends at 1,000
  characters, as today. An agent can still choose a community that isn't named, or "not sure". This corrects the
  answer to Q2. (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8255982823))
- Q: How does a stored text conversation keep "not sure" apart from a team? (Q13) → A: Option A. It stores the
  agent's own community, which an agent can never name. The model's choice is "not sure" with a space, which no ID
  can have. (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8255982823))
- Q: When does the manual check of an unsure agent count as passed? (Q14) → A: Option A. Only if a handover to
  Routing without a community is recorded, in at most three tries, together with "E2E 09" in the next recorded round
  in `int`. If none is recorded, a new issue follows. "E2E 09" stays the acceptance of this issue. (@marvinbuss,
  [answer](https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8255982823))
- Q: What is an agent told about a connected community that isn't routable? → A: The same as about every other
  connected one. Such a handover is offered today, and FR-001 and FR-006 keep it. (agent decision Q15,
  confirmed by @marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8256339731))
- Q: On which connections do we test that both teams learn about each other through Routing? (Q16) → A: Option A.
  Without the connection between the teams, for all 4 agents, and at Tech Desk also with it. (@marvinbuss,
  [answer](https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8256339731))

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Change to a topic of another team (Priority: P1)

A caller at Technical Support asks for an order and gets the answer.

**Why this priority**: It is the reported fault. The caller got no help for something that the service can do.

**Independent Test**: Use the communities and arrows of R16, without a connection between the communities, and look at
what each agent is told about Routing.

**Acceptance Scenarios**:

1. **Given** Tech Desk is active, **When** the caller asks where an order is, in text or voice, **Then** the
   handover to Routing says what Billing and its agents do, including orders and deliveries, and the request
   can reach Order Status.
2. **Given** Device Repair is active, **When** the caller asks the same, **Then** the same holds.
3. **Given** Billing isn't connected to Technical Support, and Billing Desk or Order Status is active, **When** the
   caller asks about a broken device, **Then** the handover to Routing says what the technical community and its
   agents do.

---

### User Story 2 - An agent that isn't sure (Priority: P1)

A caller asks for something that the agent can't handle, and the agent can't tell which team can.

**Why this priority**: The agent guessed in the recorded call, and the caller got stuck.

**Independent Test**: Read what an agent is told to do in this case, and carry out that handover.

**Acceptance Scenarios**:

1. **Given** an agent can't handle a request and isn't sure who can, **When** it decides, **Then** it is told
   to hand over to Routing with the choice "not sure" instead of refusing or guessing.
2. **Given** a revision with its own copy of the platform rules, such as R16, **When** a conversation runs,
   **Then** the agent is told the same, without a change by an editor.
3. **Given** an agent chose "not sure", **When** Routing gets the request, **Then** it can hand over only to agents
   of the communities that the agent could have named, also after it asked the caller a question.

---

### User Story 3 - Large configurations keep working (Priority: P2)

A configuration with many communities and long descriptions still runs, with all its handovers.

**Why this priority**: The text is part of every request to the model.

**Independent Test**: Use the largest allowed configuration, and a request close to the input limit.

**Acceptance Scenarios**:

1. **Given** more descriptions than fit, **When** the text is built, **Then** it keeps its limit, still
   names every community that it names today, and what the agents do is shortened first.
2. **Given** a request that is too large only because of the new text, **When** it is sent, **Then** the new
   text is left out, today's text stays, and no handover is lost.

### Edge Cases

- An agent has no description: its name is used.
- An agent of another community is disabled: it isn't mentioned.
- A community is disabled or has no usable entry agent: it isn't mentioned, as today.
- A community isn't routable: Routing doesn't name it, as today. A direct connection to it still works, and its
  handover gets the new text too (agent decision Q15).
- The agent's community is connected to every other one: Routing isn't offered, as today.
- The request is still too large without the new text: then handovers are left out as today.
- A handover to a named community is already running: Routing keeps its limits as today.
- Only one other community can be reached through Routing: "not sure" then has the same effect as its name.
- A community is directly connected: its handover also says what its agents do, in the same way. "Not sure" doesn't
  cover it.
- The names alone are longer than the limit: the text ends at the limit, as today, so the last communities aren't
  named. They can still be chosen (Q12).
- A text conversation is continued later while Routing still has a "not sure" request: the limit still holds,
  with the communities of the revision that is then used.
- The revision was published before this change: the new text appears without a new publish.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The handover to Routing MUST tell an ordinary agent what each community that it can name does,
  and what the enabled agents of that community do. The handover to a directly connected community MUST also say
  what the enabled agents of that community do. Both hold in text and in voice.
- **FR-002**: Next to the communities, the handover to Routing MUST offer one more choice, "not sure", and say that
  it is for a request that the agent can't handle if it isn't sure which of them can. Routing MUST then choose
  only among these communities, for as long as it is limited after a named community today.
- **FR-003**: The text of a handover MUST have at most 1,000 characters. Every community that is named today MUST
  still be named. If the names alone are longer, the text MUST end at the limit, as today. What the agents do MUST
  be shortened first, then what the communities do, equally for all.
  The text for a connected community MUST follow the same rules.
  With the communities of R16 the text MUST have at most 500 characters.
- **FR-004**: If a request to the model would be too large, the new text and the choice "not sure" MUST be left out
  before any handover, and today's text MUST be used instead. The log MUST say so.
- **FR-005**: FR-001 to FR-004 MUST hold for revisions that are already published, also with their own
  platform rules.
- **FR-006**: Who may reach whom MUST NOT change, directly or through Routing. Every handover MUST pass
  the same checks and be recorded as today. A "not sure" handover is recorded without a community.
- **FR-007**: The note in the Instructions tab and the documentation MUST say that agents of other communities
  read an agent's description too.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With the communities and arrows of R16, the handover to Routing at Tech Desk names orders and
  deliveries, with at most 500 characters.
- **SC-002**: For each of the 4 working agents of R16, without a connection between the communities, in text and in
  voice, the handover to Routing says what the other community and its agents do: 8 of 8 cases. At Tech Desk it
  says the same if Billing is connected to Technical Support: 2 of 2 cases.
- **SC-003**: With the largest allowed configuration, the text keeps its limit of 1,000 characters, and every
  handover that is offered today is still offered.
- **SC-004**: After the deployment, the recorded call "E2E 09" reaches Order Status.

## Out of scope

- New connections or arrows, and changes to existing configurations.
- What Routing itself is told, and what the voice assistant is told.
- Changes to the limits of steps, time and input size.
- Changes to the shipped platform rules (Q7).

## Assumptions

- R16 isn't in the repository. Its communities, agents and arrows are taken from the issue and from the tests
  of #659. The tests give Billing and Order Status descriptions that mention orders and deliveries.
- The graph of the tests of #659 connects Billing to Technical Support. Whether R16 does isn't known here, so the
  tests cover both (Q16).
- Tests decide what an agent is told and which handovers work. Whether the real model chooses well is checked
  in the recorded call.
