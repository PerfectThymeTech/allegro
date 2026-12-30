# Feature Specification: Allegro answers sooner in voice

**Issue**: [#587](https://github.com/PerfectThymeTech/allegro/issues/587)

**Observed behavior**: In 20 simulated calls in `int` on 30 December, half of the answers
that need an agent came after more than 4.3 s, and one in ten after more than 9.4 s. The
voice itself needs about 1.4 s of that.

**Expected behavior**: The caller hears the first sentence of an answer while the agent
still writes the rest. Routing hands a request to the right agent in one step.

**Cause**: In voice, the whole answer is collected before any of it is spoken. Routing can
hand over only to the first agent of a community, which then hands on. This second
handover happened in 9 of 29 first requests and cost about 3 s each time.

```sdd-scope
{
  "repair": false,
  "expected": "In voice, the first sentence of an answer is given to the voice while the agent still writes the rest, and nothing is said twice. In voice and text, Routing can hand over directly to every enabled agent of the communities it can reach. The time to the first spoken sentence is logged.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear answers sooner, and requests reach another agent directly."},
    "intentChanged": {"value": "yes", "fact": "FR-008 and FR-027 of feature 007 let Routing hand over only to the first agent of a community, which hands on. Routing now reaches the other agents too."},
    "interaction": {"value": "yes", "fact": "The Handovers tab of Routing gets one corrected sentence, because it names only the first agent of each community. No control or layout changes."},
    "interface": {"value": "yes", "fact": "The log event of a voice turn gets additional durations. Messages to clients and the configuration format stay the same."},
    "data": {"value": "no", "fact": "No stored field or format changes. The history keeps its kinds of entries."},
    "access": {"value": "yes", "fact": "Routing may hand callers to an enabled agent that no link reaches today, so its tools become reachable for them. Sign-in, roles and the tools of each agent stay."},
    "security": {"value": "no", "fact": "Every handover is still checked against the published configuration when it is applied. Disabled agents and communities stay out of reach."},
    "privacy": {"value": "no", "fact": "No further words are kept, sent or logged."},
    "breaking": {"value": "no", "fact": "Published configurations work without a change."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/feature-answer-sooner-in-voice` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "Answer sooner in voice: first sentence at once and one handover"

**Changes**: FR-008 and FR-027 of
[specs/007-shared-conversation-history](../007-shared-conversation-history/spec.md), only
for Routing: it may hand over to every enabled agent of a community that it can reach, not
only to the first one. Nothing in 007 is edited.

Acceptance scenarios: User Story 1 has the first sentence, the interruption, the failure and the handover, User Story 2 the direct handover.

Visual decision: one corrected sentence in the Handovers tab of Routing, above its list of communities, which stays as it is: callers can be handed to every enabled agent of these communities, and to the first agent when none fits better

Diagram decision: not required

## User Scenarios & Testing

### User Story 1 - The first sentence comes at once (Priority: P1)

As a caller, I want to hear the start of an answer as soon as it exists, so that I don't
wait in silence.

**Why this priority**: It helps with every answer of an agent that has more than one
sentence.

**Independent Test**: Let an agent write a slow answer of several sentences, and check
when the voice gets the first one and what is said in total.

**Acceptance Scenarios**:

1. **Given** an agent writes a slow answer of several sentences, **When** the first one is
   complete, **Then** the voice gets it before the last one is written.
2. **Given** the first sentence was given to the voice, **When** the answer is complete,
   **Then** the caller hears the rest once, in order and without the first sentence.
3. **Given** the first sentence is being spoken, **When** the caller interrupts, **Then**
   the rest isn't spoken, and the history says what wasn't delivered, as today.
4. **Given** the first sentence was spoken, **When** the agent fails, **Then** the caller
   hears today's sentence for a failure, and the history keeps what was heard.
5. **Given** an agent wrote something and then hands over or uses a tool, **When** the
   final answer comes, **Then** nothing that was already spoken is said again.

### User Story 2 - One handover to the right agent (Priority: P1)

As a caller or a user in text, I want my request to reach the right agent directly.

**Why this priority**: It saves about 3 s in the requests that take the detour today.

**Independent Test**: Ask a question that belongs to the second agent of a community, and
count the handovers, in voice and in text.

**Acceptance Scenarios**:

1. **Given** Billing Desk is the first agent of a community and Order Status another one,
   **When** Routing gets an order question, **Then** it hands over to Order Status in one
   step.
2. **Given** no agent of the community fits better, **When** Routing hands over, **Then**
   the first agent gets the request.
3. **Given** an agent or its community is disabled, or Routing has no link to the
   community, **When** Routing chooses, **Then** it can't hand over to that agent.
4. **Given** an agent passes a request through Routing to a named community, **When**
   Routing hands it on, **Then** it can choose every enabled agent of that community and
   of no other.

### Edge Cases

- The answer has only one sentence: it is spoken as today.
- The answer has no sentence end, for example a list: it is spoken when it is complete.
- A full stop that doesn't end a sentence ("3. Januar", "Dr. Weber", "No. 12"): the split
  loses, repeats and reorders no words.
- The caller sends a new request while the rest is written: the rest is dropped as today.
- The first sentence was heard and the time for the request runs out: this is a failure,
  as in User Story 1.
- An agent has no description: Routing sees its name, as colleagues do today.
- The first agent of a community is disabled: publishing is refused, as today.
- The configuration changes during a conversation: it keeps its revision, as today.

## Requirements

### Functional Requirements

- **FR-001**: In voice, the first sentence of an agent's answer MUST be given to the voice
  while the agent still writes the rest.
- **FR-002**: The rest MUST follow in order. No part of an answer may be said twice or
  left out, unless the answer is interrupted, replaced or fails.
- **FR-003**: How long the first sentence is held back, and what happens with a sentence
  already spoken when the agent then hands over or uses a tool, is [open: Q1](questions.md).
- **FR-004**: How a very short first sentence is handled is [open: Q2](questions.md).
- **FR-005**: How the rest is given to the voice is [open: Q3](questions.md).
- **FR-006**: An interruption, a new request, a failure and the end of a call MUST be
  handled as today. The history MUST show what was given to the voice and what was not
  delivered.
- **FR-007**: The voice MUST NOT treat the first sentence as the complete answer while
  more follows.
- **FR-008**: Routing MUST be offered every enabled agent of each enabled community that it
  can reach, with the agent's description, or its name without one. This applies in voice
  and text, and also when another agent passes a request through Routing to one community.
  Whether this includes an agent that no link reaches today is [open: Q5](questions.md).
- **FR-009**: Routing MUST hand over to the best-fitting agent, and to the first agent of
  the community when none fits better. It MUST still ask one short question instead of
  guessing between two that fit equally well.
- **FR-010**: Every handover MUST be checked against the published configuration when it is
  applied. What other agents may hand over to MUST stay unchanged.
- **FR-011**: What happens when a configuration has more agents than Routing can be offered
  is [open: Q4](questions.md).
- **FR-012**: For each answered voice request, the log MUST hold the time from the caller's
  last words to the first spoken sentence, and the times at which the voice got the first
  sentence and the agent finished writing. It MUST NOT hold words of the call.
- **FR-013**: Text conversations MUST stay unchanged, except for FR-008 to FR-011.
- **FR-014**: The Handovers tab of Routing MUST say that callers can be handed to every
  enabled agent of the listed communities.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In an automated test with a slow answer, the voice gets the first sentence
  before the last one is written. This fails before the change.
- **SC-002**: In automated tests in voice and text, a question for the second agent of a
  community reaches it with one handover. This fails before the change.
- **SC-003**: In automated tests with interruptions, failures and handovers, no sentence is
  given to the voice twice.
- **SC-004**: The log of a voice call shows the time to the first spoken sentence, so that
  the next 20 simulated calls can be compared with those of 30 December.

## Assumptions

- "First agent" is the entry agent of a community in the console.
- The failure sentence stays "I could not finish that, please try again.", also after a
  first sentence was heard.
- The first agent of a community still hands on requests that reach it. Handovers between
  communities without Routing still go to the first agent.
- Agents without a description are harder to choose. The documentation recommends one.
- The change alters what Routing sees, so a Test Lab check in `int` is recorded before the
  release (constitution, principle XVIII).
- The documentation of handovers, voice calls and log events is updated in the same change.

## Out of scope

- A second, faster text model for Routing.
- Starting work before the caller has finished.
- Direct handovers from other agents to every agent of another community.
- A setting for any of this.
