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

## Clarifications

### Session 2026-12-30

All answers are from @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8216180388).

- Q: When should the voice get the first sentence, given that the agent may still hand over
  or use a tool? (Q1, FR-003) → A: As soon as the next sentence begins. What was already
  spoken stays in the history and isn't repeated.
- Q: How is a very short first sentence handled? (Q2, FR-004) → A: With fewer than five
  words, it is spoken together with the next sentence.
- Q: How does the rest follow? (Q3, FR-005) → A: In one piece when the answer is complete,
  split by size as today. If the log of the next calls shows a gap after the first
  sentence, sentence by sentence becomes a follow-up. Nothing is prepared for it now.
- Q: What if there are more agents than Routing can be offered? (Q4, FR-011) → A: Goodbye
  and the first agent of every community always fit in. The others follow in a fixed order
  until the limit, and the log says when some are left out.
- Q: Does Routing also reach an agent without a link? (Q5, FR-008, FR-014) → A: Yes, every
  enabled agent of the community. The Handovers tab and the release notes say it clearly.
- Added in the same comment: a remark that waits to be sent doesn't come after the first
  sentence (FR-006). The logged fields can be used for #602 too: the answer begins with its
  first spoken word, and a remark isn't an answer (FR-012). Direct handovers come first,
  then the first sentence, and each works on its own.
- Q: What does the caller hear when a sentence was spoken and the agent then uses a tool or
  hands over? (Q6, FR-006) → A: A new wait begins, with the same pauses and remarks as any
  other wait. (agent decision Q6)
- Q: Which time counts when a sentence was spoken before a tool or a handover? (Q7, FR-012)
  → A: The time to the answer that follows. What came before counts like a remark. (agent
  decision Q7)
- Q: What limits the agents that Routing is offered? (Q8, FR-011) → A: Only the size of the
  model request, which is always reached first. If no other agent fits, the request is the
  one of today. (agent decision Q8)
- Q: What if an agent is left out and no link reaches it? (Q9, FR-011, FR-014) → A: It stays
  out of reach, as today, and the notice for editors says so. (agent decision Q9)
- Q: Until when can a first sentence be withdrawn? (Q10, FR-002) → A: Until the last check
  before it is written to the voice. After that it counts as sent. (agent decision Q10)
- Q: Which time counts if the caller interrupts while the agent still writes? (Q11, FR-012)
  → A: None. The turn counts as interrupted, because the sentence could still turn out to be
  a remark. (agent decision Q11)
- Q: What becomes of a first sentence that is withdrawn? (Q13, FR-002, FR-005) → A: Nothing
  waits for it, and the whole answer is spoken as today. (agent decision Q13)
- Q: Where do the further agents stand in Routing's list? (Q14, FR-011) → A: After today's
  list, in the order of their names, so that nothing of today's request changes. (agent
  decision Q14)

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
6. **Given** an agent wrote only one sentence and then hands over or uses a tool, **Then**
   the caller doesn't hear that sentence, as today.
7. **Given** a remark waits to be sent, **When** the first sentence is ready, **Then** the
   remark is never sent.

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
- The whole answer is ready before the first sentence can be sent: it is spoken as today.
- The first sentence is "Sure.": it is spoken together with the next one, also if both are
  short.
- The answer is complete at the moment the first sentence is sent: the caller hears each
  sentence once.
- The caller interrupts after the first sentence, and the agent then uses a tool: the log
  shows an interrupted turn and no time to an answer.
- A sentence was spoken and the agent then uses a slow tool: remarks can come again.
- A configuration has more agents than fit: the ones left out are reached through the links
  from the first agent of their community, as today. Without a link they stay out of reach.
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
- **FR-003**: The voice MUST get the first sentence as soon as the next sentence begins. A
  single sentence before a handover or a tool MUST stay unheard, as today. A sentence that
  was already spoken MUST stay in the history, and the next agent MUST see that the caller
  has heard it.
- **FR-004**: A first sentence with fewer than five words MUST be given to the voice
  together with the next one.
- **FR-005**: The rest MUST be given to the voice in one piece when the answer is complete,
  split by size as today.
- **FR-006**: An interruption, a new request, a failure and the end of a call MUST be
  handled as today. The history MUST show what was given to the voice and what was not
  delivered. A remark that waits to be sent MUST NOT come after the first sentence, and no
  remark MUST come between the first sentence and the rest. If the agent uses a tool or
  hands over after a spoken sentence, a new wait MUST begin.
- **FR-007**: The voice MUST NOT treat the first sentence as the complete answer while
  more follows.
- **FR-008**: Routing MUST be offered every enabled agent of each enabled community that it
  can reach, with the agent's description, or its name without one. This applies in voice
  and text, and also when another agent passes a request through Routing to one community.
  This includes agents that no link reaches.
- **FR-009**: Routing MUST hand over to the best-fitting agent, and to the first agent of
  the community when none fits better. It MUST still ask one short question instead of
  guessing between two that fit equally well.
- **FR-010**: Every handover MUST be checked against the published configuration when it is
  applied. What other agents may hand over to MUST stay unchanged.
- **FR-011**: Goodbye and the first agent of every community MUST always be offered to
  Routing. The other agents MUST follow in a fixed order as long as the request fits. No
  request that works today may fail because other agents are offered. The log MUST say when
  some are left out, and how many.
- **FR-012**: For each answered voice request, the log MUST hold the time from the
  caller's last words to the first spoken word of the answer, and the times at which the
  voice got the first sentence and the agent finished writing. It MUST show a silence
  between the first sentence and the rest, and whether the request was handed over.
  Greetings, remarks, failure sentences and what was spoken before a tool or a handover
  aren't answers. If the caller interrupts while the agent still writes, or before a word
  of the answer was spoken, the request counts as interrupted and not as answered. The
  names and meanings MUST fit #602, and the log MUST NOT hold words of the call.
- **FR-013**: Text conversations MUST stay unchanged, except for FR-008 to FR-011.
- **FR-014**: The Handovers tab of Routing MUST say that callers can be handed to every
  enabled agent of the listed communities, also without a link. The release notes MUST say
  the same, and that in a very large configuration some agents need a link.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In an automated test with a slow answer, the voice gets the first sentence
  before the last one is written. This fails before the change.
- **SC-002**: In automated tests in voice and text, a question for the second agent of a
  community reaches it with one handover. This fails before the change.
- **SC-003**: In automated tests with interruptions, failures and handovers, no sentence is
  given to the voice twice.
- **SC-004**: The log of a voice call shows the time to the first spoken word of the
  answer, which is the start of its first sentence, so that the next 20 simulated calls can
  be compared with those of 30 December.
- **SC-005**: In an automated test with 200 agents in 50 communities, a request at Routing
  succeeds, every community stays reachable, and the log says how many agents are left out.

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
- Speaking the rest sentence by sentence. It is a possible follow-up if the log shows gaps.
