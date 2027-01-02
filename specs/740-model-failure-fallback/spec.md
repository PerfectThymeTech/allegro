# Feature Specification: A conversation goes on when a model fails

**Issue**: [#740](https://github.com/PerfectThymeTech/allegro/issues/740)

**Observed behavior**: If the voice model refuses a start twice, or its connection breaks during
a call, the call ends with an error and the caller hears nothing. If the text model fails, the
caller hears that the request couldn't be finished. Nothing tries another model, although `int`
has two voice models and two text models.

**Expected behavior**: The conversation goes on with the other model. A broken voice connection
starts again once. If nothing works, the caller hears a recorded sentence, and the call ends in
an orderly way with a reason of its own.

```sdd-scope
{
  "repair": false,
  "expected": "When a voice or text model fails, the conversation goes on with the other model or a new voice connection. If nothing works, the caller hears a recorded sentence and the call ends with the reason that the service is not available. Operators see it in the log, an alarm and on Overview, and testers can pretend each failure.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear new sentences, testers get a new choice in Test Lab, and operators get a notice and an alarm."},
    "intentChanged": {"value": "yes", "fact": "Feature 696 rules out another voice model and a new start of a running call, and feature 605 rules out a second text model after a failure. This feature changes these rules."},
    "interaction": {"value": "yes", "fact": "Test Lab gets a choice for a pretended failure, and Overview gets a notice."},
    "interface": {"value": "yes", "fact": "The end of a call gets a new reason, the start of a test can name a pretended failure, and the service status and the log say which model is replaced."},
    "data": {"value": "yes", "fact": "The stored record of a running call can hold more than two voice starts, and the stored end of a conversation can have the new reason."},
    "access": {"value": "no", "fact": "Sign-in and roles stay. Only people who may start a test today can pretend a failure."},
    "security": {"value": "no", "fact": "The other models are in the same account and are reached with the same identity and the same checks."},
    "privacy": {"value": "no", "fact": "What was said goes again only to models of the same environment that already process it. The log gets fixed codes and no words of the call."},
    "breaking": {"value": "no", "fact": "Existing messages and records keep their form. An environment with one model of a kind keeps working."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores today's behavior."}
  }
}
```

Acceptance scenarios: User Story 1 covers the voice model, User Story 2 the text model, User Story 3 the last sentence, and User Story 4 the switch to the other model after many failures, the notices and Test Lab.

**Feature Branch**: `copilot/feature-conversation-falls-back-to-other-models` | **Created**: 2027-01-02 | **Status**: Draft, waiting for the answers to clarify round 1

**Input**: "A conversation goes on when a model fails"

**Builds on**: the second attempt of a refused voice start
([696](../696-voice-start-second-attempt/spec.md)), the choice between two text models
([605](../605-fast-routing-model/spec.md)) and the shared history of a conversation
([007](../007-shared-conversation-history/spec.md)).

**Earlier rules that this feature changes**:

- Feature 696: no third attempt, no other voice model, and no new start of a call that has begun.
- Feature 605: if a request to the fast model fails, the main model doesn't step in. Whether this
  changes is Q9.

A value marked with a question, such as *(Q2)*, is the agent's proposal until that question in
[questions.md](questions.md) is answered.

## Clarifications

No answers yet.

## User Scenarios & Testing

### User Story 1 - The voice comes back (Priority: P1)

As a caller, I want my call to begin and to go on although the voice model has a fault, so that I
don't hear silence or lose what I already said.

**Why this priority**: Without a voice there is no call.

**Independent Test**: Use a voice model that refuses two starts, and one whose connection breaks
after some sentences. Listen to both calls.

**Acceptance Scenarios**:

1. **Given** a voice model that refuses a start twice and an environment with another voice
   model, **When** a call starts, **Then** it begins with the other one, and the caller hears one
   greeting and no error.
2. **Given** the same refusals and no other voice model, **When** a call starts, **Then** User
   Story 3 applies.
3. **Given** a running call, **When** its voice connection breaks, **Then** the voice is back
   within three seconds *(counted as in Q3)* and says "Sorry, I lost you for a moment" in the
   language of the call.
4. **Given** a call that came back, **When** the caller refers to something said before the
   break, **Then** the answer takes it into account.
5. **Given** a request that an agent was working on during the break, **When** the voice is back,
   **Then** the caller hears its answer, and nothing was done twice *(Q6)*.
6. **Given** a call that already came back once, **When** the connection breaks again, **Then**
   User Story 3 applies.

### User Story 2 - The answer still comes (Priority: P1)

As a caller, I want an answer although the main text model fails or is too slow, so that I don't
have to ask again.

**Why this priority**: Every answer needs a text model, and a voice call can't even start without
it today.

**Independent Test**: Use a main text model that fails, and one that doesn't answer. Ask something
by voice and by text.

**Acceptance Scenarios**:

1. **Given** a main text model that fails, **When** a person asks something, **Then** the same
   request goes to the fast model once, and the person gets its answer.
2. **Given** a main text model without a first word within its limit *(Q7)*, **When** a caller
   asks something, **Then** the fast model answers, and the caller hears at most the usual short
   remark before.
3. **Given** a tool that already ran for this request, **When** the fast model takes over,
   **Then** it uses the result, and the tool doesn't run again.
4. **Given** a main text model that fails, **When** a voice call starts, **Then** it begins.
5. **Given** an environment without a fast model, **When** the main one fails, **Then** there is
   no second request.

### User Story 3 - A clear last sentence (Priority: P1)

As a caller, I want to hear that the service isn't available, so that I don't wait in silence. As
the operator of a connector, I want a reason that I can act on.

**Why this priority**: It is what remains when the other stories can't help.

**Independent Test**: Let every model fail, start a call, and read how it ended.

**Acceptance Scenarios**:

1. **Given** that no voice model can be reached, **When** a call starts or its voice can't come
   back, **Then** the caller hears the recorded sentence in the language of the call, and the
   call ends.
2. **Given** that the text models fail as described in Q10, **When** a caller asks something,
   **Then** the same happens.
3. **Given** such an end, **When** a connector reads it, **Then** it is an orderly end with the
   reason "service not available", which no other end has.
4. **Given** a text conversation in which both text models fail as described in Q10, **When** it
   ends, **Then** the person reads the same sentence, and the end has the same reason.
5. **Given** such an end, **When** the next call starts, **Then** nothing of the ended call
   occupies a place.

### User Story 4 - Operators see it, and testers can try it (Priority: P2)

As an operator, I want new calls to avoid a broken model and to be told about it. As a tester, I
want to cause every failure on purpose.

**Why this priority**: Calls already go on without it, but slower and unnoticed.

**Independent Test**: Choose each pretended failure in Test Lab and start a test. Let a model fail
often, and look at the next call, the log, the alarm and Overview.

**Acceptance Scenarios**:

1. **Given** many failures of a model in a short time *(Q11)*, **When** a new call starts,
   **Then** it uses the other model at once, without trying the broken one.
2. **Given** a model that was avoided for a minute, **When** the next call starts, **Then** the
   model is tried again. If it works, all calls use it again; if not, the minute starts again.
3. **Given** a conversation that went on with another model or connection, or ended with the last
   sentence, **When** an operator reads the log, **Then** it says what failed and what replaced it.
4. **Given** a broken model or a call that ended with the last sentence, **When** this happens,
   **Then** an alarm is raised, and Overview shows a notice *(Q14)*.
5. **Given** Test Lab, **When** a tester chooses a pretended failure and starts a test, **Then**
   this test behaves as if the failure were real, and no other conversation does *(Q13)*.

### Edge Cases

- A voice start gets no answer at all: the time of the start is over, so the other model isn't
  tried *(Q2)*. The failure counts for FR-012.
- The sign-in is refused: the other model uses the same sign-in, so nothing else is tried.
- The caller hangs up, or the call reaches its time limit, while another model is being tried:
  the call ends as today, without the last sentence.
- The voice connection breaks during the goodbye: the call ends as today and isn't started again.
- The other model is marked as broken too: the one whose minute ends first is tried once.
- The main model answers after the fast one took over: its late answer is dropped.
- A tool or the store of the conversations fails, not a model: nothing in this feature applies.
- The environment is restarted: the knowledge about broken models is lost, and the first calls
  find out again.
- The language of the call has no recording *(Q12)*: the English one is played.

## Requirements

### Functional Requirements

**Voice model**

- **FR-001**: If both attempts of a voice start fail, the runtime MUST make one attempt with the
  other voice model of the environment, if there is one. The cases in which feature 696 makes no
  second attempt MUST NOT lead to one with the other model either.
- **FR-002**: All attempts together MUST fit in the ten seconds that a start has today *(Q2)*.
- **FR-003**: If the voice connection of a running call breaks, the runtime MUST start the voice
  again once per call, within three seconds after it notices the break *(Q3)*, with the model
  that Q4 decides.
- **FR-004**: The voice MUST then say "Sorry, I lost you for a moment" in the language of the
  call, and MUST NOT greet again.
- **FR-005**: The restarted voice MUST know what was said before the break *(extent: Q5)*. The
  agents MUST keep the whole history, the current agent and the results of tools.
- **FR-006**: A request in progress during the break MUST be finished and answered once *(Q6)*.

**Text model**

- **FR-007**: If a request of an agent to the main text model fails or exceeds its limit *(Q7)*,
  the same request MUST go to the fast model once. This includes the greeting, the goodbye and the
  check of the text model before a voice call.
- **FR-008**: The fast model MUST NOT take over once the person has received words of this answer
  *(Q8)*. Tools that ran MUST NOT run again because of the change.
- **FR-009**: Whether the main model steps in for an agent set to "Fast" is open *(Q9)*.

**Last sentence**

- **FR-010**: If nothing works *(Q10)*, the caller MUST hear a fixed, recorded sentence in the
  language of the call *(Q12)* that needs no model. A person in a text conversation MUST read it.
- **FR-011**: The conversation MUST then end in an orderly way with the reason "service not
  available", and release its place. The contract MUST describe the reason for connectors.

**Many failures**

- **FR-012**: After many failures in a short time *(Q11)*, new calls MUST use the other model at
  once. After one minute, one call MUST try the first model again. Voice and text MUST be counted
  separately.

**Operators and testers**

- **FR-013**: The log MUST have an entry for every change of a model, every new start of the
  voice and every last sentence, with fixed codes and without words of the call or text of the
  service. The runbook MUST explain them.
- **FR-014**: An alarm MUST be raised and Overview MUST show a notice *(when: Q14)*.
- **FR-015**: Test Lab MUST offer a pretended failure for each case: the voice model refuses the
  start, the voice connection breaks during the call, the main text model fails, the main text
  model is too slow, a model is marked as broken, and nothing works. A test with one MUST be
  recognizable in the log, and the choice MUST NOT be possible outside a test *(Q13)*.
- **FR-016**: The other voice model of an environment MUST be named in its configuration. An
  environment without one MUST keep working as today, apart from the last sentence.

### Visual and reading order

Visual decision: Overview shows the notice as the first entry of the existing card for things that need attention, with the model, what replaces it and since when. Test Lab shows one list "Pretend a failure" with the other choices before the start, set to "None", and a line in the running test names the chosen failure. Reading order: the choice of the version, the voice, then the pretended failure, then Start.

Diagram decision: required

### Key Entities

- **Other model**: the second voice or text model of the same environment.
- **Broken model**: a model that new calls avoid for a minute after many failures.
- **Last sentence**: a recorded sentence for each language, which plays without any model.
- **Pretended failure**: a choice for one test that makes a model look broken for this test only.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In automated tests, each failure of User Stories 1 and 2 ends in a conversation
  that goes on, if the environment has another model. Before the change, each ends with an error
  or a request that isn't finished.
- **SC-002**: In automated tests, the voice is back within three seconds after the break is
  noticed, and never more than once per call.
- **SC-003**: In automated tests, no conversation ends because of a failed model without the last
  sentence and the reason "service not available".
- **SC-004**: In automated tests, a new call makes no attempt with a broken model until its minute
  is over.
- **SC-005**: A tester can cause every case of FR-015 in `int` without changing the environment.
- **SC-006**: Every existing test of starts, answers and ends passes unchanged, except those that
  state a rule named under *Earlier rules that this feature changes*.

## Assumptions

- The last sentence is "I'm sorry, our service isn't available right now." It doesn't ask the
  caller to call again, because a connector may send the call elsewhere. The recordings are made
  once, checked by a person and delivered with the application.
- The sentence after a break is spoken by the voice model in the language of the call, so the
  English words of the issue stand for their meaning.
- The same voices exist for both voice models, so the caller keeps the chosen voice.
- There is no connector yet. This feature only provides the reason that one can act on.
- One copy of the service runs today, so it can count failures on its own.
- Judges, simulated callers and the shortening of a long conversation keep the main model.

## Out of scope

- A second region (PerfectThymeTech/allegro#732) and a failing database.
- A connector that sends the call elsewhere.
- More than one new start of the voice per call, and a third model of a kind.
- A change back to the first model during a running call.
