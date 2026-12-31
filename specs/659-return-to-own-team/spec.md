# Feature Specification: An agent can return to its own team

**Feature Branch**: `copilot/fix-agent-return-to-team-issue`

**Issue**: #659

**Created**: 2026-12-31

**Status**: Draft

**Input**: [An agent can't return to its own team, so callers are told to contact billing support](https://github.com/PerfectThymeTech/allegro/issues/659)

**Observed**: In `int`, with revision R16 in a text conversation, Order Status answers a question about
an order. The caller then asks about an invoice. Order Status tells the caller to contact billing
support, although Billing Desk is the entry agent of the same community.

**Expected**: Order Status hands over to Billing Desk, and the caller gets an answer in the same
conversation. No editor has to draw an arrow for this.

```sdd-scope
{
  "repair": true,
  "expected": "After an answer from an agent that isn't the entry agent of its community, a question on another topic reaches the entry agent of that community, in text and in voice, without an arrow.",
  "source": {
    "kind": "contract",
    "revision": "commit:cec3b28d5abb2c361cf2a81a458b760bdc7bec11",
    "reference": "specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules",
    "authority": "Merged handover contract of feature 007: before answering, an agent checks whether the request belongs to it and hands over when another destination fits better."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers reach an agent that they can't reach today, and editors see a new row in the Handovers tab."},
    "intentChanged": {"value": "yes", "fact": "FR-008 of feature 007 lets an agent hand over within its community only along an arrow, and FR-010 of feature 587 kept that. The way back to the entry agent now needs no arrow."},
    "interaction": {"value": "yes", "fact": "The Handovers tab of an agent shows a locked row for the entry agent of its community. Callers hear an answer instead of an error when agents passed a request on until the limit."},
    "interface": {"value": "no", "fact": "No request, answer, event or stored field is added or changed. The new handover uses the existing kind for colleagues."},
    "data": {"value": "no", "fact": "Nothing new is stored. The way back follows from the published community and its entry agent."},
    "access": {"value": "yes", "fact": "An agent can hand over to the entry agent of its community, and so to its tools, also where an editor drew no arrow. A missing arrow no longer prevents this."},
    "security": {"value": "no", "fact": "Every handover is still checked against the published configuration, and the receiving agent still has only its own tools."},
    "privacy": {"value": "no", "fact": "Every agent of a conversation already sees the whole shared history. No new data is collected, shown or kept."},
    "breaking": {"value": "no", "fact": "Published revisions stay valid and unchanged. Existing handovers stay offered."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change removes the way back. No stored data has to be repaired."}
  }
}
```

**Restores**: [FR-023 of `specs/007-shared-conversation-history`](../007-shared-conversation-history/spec.md)
(a request reaches the agent that should handle it).

**Changes**: [FR-008 of `specs/007-shared-conversation-history`](../007-shared-conversation-history/spec.md)
(within a community only along an arrow) and
[FR-010 of `specs/587-answer-sooner-voice`](../587-answer-sooner-voice/spec.md)
(other agents keep their handovers), only for the way back to the entry agent.

Acceptance scenarios: new cases for the way back in Billing and in the technical community, in text and voice, for a loop, for the exceptions and for the Handovers tab, listed below.

Visual decision: one locked row in the Handovers tab, listed with the colleagues above connected communities, Routing and Goodbye. It names the entry agent and says that it is the entry agent of the community and can't be removed. If an arrow leads there, only the arrow's row is shown. The graph stays as it is.

Diagram decision: not required

## Clarifications

### Session 2026-12-31

- Q: What stops two agents of a community from passing the same request back and forth? (Q1) → A: Option A.
  The agents are told, in text and voice, not to hand a request back to an agent that couldn't help with it,
  but to say that they can't help. The existing limits stay as the safety net. A caller must never hear an
  error because two agents passed the request on: at the limit, the agent that has the request says what it
  can't do and what it can. (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241086938))
- Q: Should the entry agent also reach agents of its own community to which no arrow leads? (Q2) → A:
  Option A. No, only the way back is new. (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241086938))
- Q: What happens when the time for a request, not its steps, runs out in a loop? (Q5, replaces the agent
  decision Q3) → A: Option C, without any rule about the time. The step limit ends a loop before the time does.
  A very slow model or tool is a different fault and keeps its own message. The gap is a known limit.
  (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241477969))
- Q: What gives way if the way back makes a very large request exceed the input limit? (Q6) → A: Option A. The
  way back is left out as a whole, with its sentence, and the log says so. The text about a request that was
  passed on is one fixed sentence. (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241477969))
- Q: What happens to an unfinished transfer when Routing has to answer in the last step? (Q7) → A: Option A. It
  ends with that answer. If Routing asks a question earlier, the transfer goes on as today.
  (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241477969))
- Q: When is the wider access reviewed? (Q4) → A: Option A. The review is deferred until before the change is
  activated in `int`, as for #587. (@marvinbuss, [answer](https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241477969))
- Q: Does "always offered" in FR-001 also hold in the last step of a request? → A: No. FR-001 and FR-009 now name
  this exception, which follows from the answer to Q1. (agent decision Q11)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Change the topic within one community (Priority: P1)

A caller asks about an order and then about an invoice, and gets both answers.

**Why this priority**: It is the reported fault. Callers are sent elsewhere for help that this service offers.

**Independent Test**: Use the communities and arrows of R16, let Order Status answer, then ask about an invoice.

**Acceptance Scenarios**:

1. **Given** Order Status answered and no arrow leads from it to Billing Desk, **When** the caller asks
   about an invoice in text, **Then** Order Status can hand over to Billing Desk, and Billing Desk answers.
2. **Given** the same in a voice call, **When** the caller asks about an invoice, **Then** the same happens.
3. **Given** Device Repair answered and no arrow leads from it to Tech Desk, **When** the caller asks
   something for Tech Desk, in text or voice, **Then** Tech Desk gets the request.

---

### User Story 2 - No passing back and forth (Priority: P1)

A caller asks for something that no agent of the community can do, and is told so.

**Why this priority**: The way back makes a loop between two agents possible where there was none.

**Independent Test**: Let two agents of a community hand the same request to each other again and again.

**Acceptance Scenarios**:

1. **Given** the entry agent got the request from a colleague and can't help, and no other agent fits,
   **When** it replies, **Then** it says so.
2. **Given** two agents keep handing over the same request, in text or voice, **When** the step limit
   is reached, **Then** the agent that has the request says what it can't do and what it can. The caller
   hears no error, and the conversation stays usable.

---

### User Story 3 - See the way back in Agent Studio (Priority: P2)

An editor sees that an agent can always return to the entry agent of its community.

**Why this priority**: Without it, the tab would hide a handover that callers get.

**Independent Test**: Open the Handovers tab of an agent without an arrow to its entry agent.

**Acceptance Scenarios**:

1. **Given** no arrow leads to the entry agent, **When** an editor opens the tab, **Then** a locked row
   names the entry agent and says why it is there.
2. **Given** an arrow leads there, **When** the editor opens the tab, **Then** the entry agent is listed
   once, with the arrow that can be removed. After removing it, the locked row is shown.

### Edge Cases

- The agent is the entry agent itself: it gets no way back to itself.
- The entry agent is disabled, missing or in another community: it isn't offered, and the row says why.
- The agent or its community is disabled: nothing is offered, as today.
- The community isn't routable: the way back is offered too, because Routing isn't involved.
- An arrow to the entry agent exists: it is offered once.
- The revision was published before this change, such as R16: the way back works without a new publish.
- One request has parts for two agents: a handover back for the second part is still possible, as long as
  steps are left for an answer.
- The model or a tool fails or is so slow that the time runs out: the caller gets today's message.
- A request to the model would be too large with the way back: it is left out of this request.
- Routing has to answer in the last step of a request, during a transfer: the transfer ends, so the caller's
  next question can reach every community.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: An ordinary agent MUST always be offered the entry agent of its own community, without an
  arrow, in text and in voice, unless it is that entry agent or FR-002 excludes it. It MAY be left out only in
  two cases: where the request to the model would otherwise be too large, which MUST be logged, and in the last
  step of a request, where no agent could answer after a handover (FR-010).
- **FR-002**: The entry agent MUST be offered only once, also when an arrow leads to it. It MUST NOT be
  offered when it or the community is disabled, or when it isn't a valid entry agent of the community.
- **FR-003**: This MUST also hold in communities that aren't routable and in revisions that were
  published earlier, without a new publish.
- **FR-004**: The entry agent MUST answer the request or hand it on. If it can't help and no agent that it
  can reach fits, it MUST say so. It hands on only where it can today: within its community along its arrows.
- **FR-005**: An agent that gets a request from another agent MUST be told, in text and voice, not to hand it
  back to an agent that couldn't help with it, but to say that it can't help. Another part of the request
  MAY still go back. This MUST work without a change by an editor.
- **FR-010**: The existing limits of steps and time for one request MUST apply to the way back, with the same
  values. If agents pass a request on until the step limit, the caller MUST NOT get an error: the agent that has
  the request MUST answer and say what it can't do and what it can. If this is Routing during a transfer, the
  transfer MUST end with that answer.
- **FR-006**: Every handover over the way back MUST pass the same checks as any other handover, and it
  MUST be recorded in the same way.
- **FR-007**: The Handovers tab MUST show exactly the handovers that callers are offered, including the
  way back, as the visual decision describes.
- **FR-008**: The documentation for editors and operators MUST say that an agent can always return to the
  entry agent of its community, and that a missing arrow doesn't prevent this.
- **FR-009**: All other handovers MUST stay unchanged, except that none is offered in the last step (FR-010).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With the communities and arrows of R16, a request for the entry agent reaches it from Order
  Status and from Device Repair, in text and in voice: 4 of 4 cases.
- **SC-002**: A forced loop between two agents ends at the step limit in text and in voice. The caller
  gets an answer and no error in every case, and the next request in the same conversation is answered.
- **SC-003**: For every shared example configuration, the Handovers tab and the calls list the same handovers.
- **SC-004**: Before release, the conversation from the issue is repeated in Test Lab in text and voice, and
  the result is recorded. The caller isn't told to contact billing support.

## Out of scope

- New arrows in existing configurations, and changes to the graph view.
- Changes to the limits of steps and time.
- Handovers to other communities, and what Routing reaches.

## Assumptions

- R16 isn't in the repository. Its communities and arrows are taken from the issue: Billing Desk and Tech
  Desk are the entry agents, and no arrow leads back to them.
- Tests decide whether the handover is offered, allowed and carried out. Whether the real model chooses it
  is checked in Test Lab, because no evaluation suite exists yet.
