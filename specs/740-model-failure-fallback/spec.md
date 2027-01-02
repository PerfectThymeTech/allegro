# Feature Specification: A conversation goes on when a model fails

**Issue**: [#740](https://github.com/PerfectThymeTech/allegro/issues/740)

**Observed behavior**: If the voice model refuses a start twice, the call ends with an error. If a
text model fails, the caller hears that the request couldn't be finished. Nothing tries another
model, although `int` has two voice models and two text models. If no model works, the end looks
like any other fault, so that a contact center can't act on it.

**Expected behavior**: The conversation goes on with the other model. If nothing works, it ends in
an orderly way with a reason of its own, "service not available".

```sdd-scope
{
  "repair": false,
  "expected": "When a voice or text model fails, the conversation goes on with the other model. If nothing works, it ends in an orderly way with the reason that the service is not available. New conversations avoid a broken model. Operators see it in the log and get an alarm.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers get an answer or an orderly end instead of an error, and operators get an alarm."},
    "intentChanged": {"value": "yes", "fact": "Feature 696 rules out another voice model, and feature 605 rules out a second text model after a failure. This feature changes these rules."},
    "interaction": {"value": "yes", "fact": "Test Lab shows a new sentence when a conversation ended because no model was available, and a caller hears a fixed sentence before a call ends because of the text models."},
    "interface": {"value": "yes", "fact": "The end of a conversation gets a new reason, and the log says which model is replaced."},
    "data": {"value": "yes", "fact": "The stored state of a running call can hold a third voice start, and the stored end of a conversation can have the new reason."},
    "access": {"value": "no", "fact": "Sign-in and roles stay."},
    "security": {"value": "no", "fact": "The other models are in the same account and are reached with the same identity and the same checks."},
    "privacy": {"value": "no", "fact": "What was said goes again only to models of the same environment that already process it. The log gets fixed codes and no words of the call."},
    "breaking": {"value": "no", "fact": "Existing messages and records keep their form. An environment with one model of a kind keeps working."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores today's behavior."}
  }
}
```

Acceptance scenarios: User Story 1 covers the voice model, User Story 2 the text model, User Story 3 the orderly end, and User Story 4 the switch to the other model after many failures, the log and the alarm.

**Feature Branch**: `copilot/feature-conversation-falls-back-to-other-models` | **Created**: 2027-01-02 | **Status**: Clarified

**Input**: "A conversation goes on when a model fails"

**Builds on**: the second attempt of a refused voice start
([696](../696-voice-start-second-attempt/spec.md)), the choice between two text models
([605](../605-fast-routing-model/spec.md)) and the shared history of a conversation
([007](../007-shared-conversation-history/spec.md)).

**Earlier rules that this feature changes**:

- Feature 696: no third attempt and no other voice model. Its rule that a call which has begun
  isn't started again stays until PerfectThymeTech/allegro#758.
- Feature 605: if a request to the fast model fails, the main model doesn't step in. Now it does.
- A call without a working voice or text model ends with an error, and so does one whose voice
  connection breaks. Now it ends in an orderly way with the reason "service not available".
- A failed request of a conversation stays open, so that the next one isn't sent to a model. Now it is
  closed at once.

**Differences from the issue**, decided in the clarifications:

- The new start of a voice that breaks during a call is PerfectThymeTech/allegro#758.
- The recorded sentence is left out **on purpose**. allegro becomes a part of a contact center that
  exists already (PerfectThymeTech/allegro#730). Its platform gets the call back with the reason and
  speaks to the caller itself. If the voice still works, it says one fixed sentence before the end.
- The notice on **Overview** and the pretended failures in Test Lab are PerfectThymeTech/allegro#763, so
  that this change stays small. Their design is in
  [the documents before the split](https://github.com/PerfectThymeTech/allegro/tree/05f82ee5cecb3b18e6c7e169328571feec864924/specs/740-model-failure-fallback).

## Clarifications

### Session 2027-01-02

- Q: Should everything in the issue come in one pull request? → A: No. The new start of a broken voice is #758. This feature has the other voice model at the start, the other text model in both directions, the avoidance of a broken model, the orderly end, the log, the alarm, the notice and the pretended failures (Q1, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: Should the other voice model only be tried within the ten seconds that a start has today? → A: Yes (Q2, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: Should the three seconds count from the moment the runtime notices the break? → A: Yes, for #758 (Q3, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: Which voice model should a broken call start again with? → A: The same one first, then the other, for #758 (Q4, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: Should a restarted voice get the newest part of a long call word for word? → A: Yes, for #758 (Q5, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: Should a request in progress during a break be finished and then answered? → A: Yes, for #758 (Q6, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: After how many seconds without a first word should the fast model take over? → A: 6 seconds for each request. In `int`, the first text came after 1.9 seconds for half and 4.9 seconds for 99 % of 442 voice answers, and after 2.1 and 8.5 seconds for 97 text answers, 30 December to 2 January (Q7, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: If a model fails after the person received the first words of an answer, should the other one stay out? → A: Yes (Q8, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: Should the main model also step in once for an agent set to "Fast"? → A: Yes, with the same limits (Q9, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: Should a conversation only end if both text models fail for two requests in a row? → A: Yes. If they already fail when a call starts, it ends at once (Q10, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: When does a model count as broken? → A: After three failures in a row within one minute; a success starts the count again (Q11, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: In which languages should the last sentence be recorded? → A: No recording. The platform of the contact center speaks to the caller, and in Test Lab one sentence on the page is enough (Q12, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: Should a pretended failure only affect the test that it was chosen for? → A: Yes. It is marked in the log, doesn't count and raises no alarm. Now for #763 (Q13, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: When do the alarm and the notice come? → A: When a model counts as broken or a conversation ended for this reason. The notice stays until one hour after the last such event and is for everyone who can open Overview; it is #763 now (Q14, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040))
- Q: What happens to a call whose voice connection breaks, until #758? → A: It ends in the same orderly way with the reason "service not available", because no voice is left and the platform can then act (agent decision Q15, [confirmed](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307558161))
- Q: What counts as one failure of a model? → A: One start of a call that the voice model didn't manage, or one request that a text model didn't answer or not within its limit. A break during a call, a caller who interrupts and a fault of the store don't count (agent decision Q16, [confirmed](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307815388))
- Q: Is a broken model left out completely? → A: No, it only loses the first place. It is still tried last, so a conversation never ends while one model might work (agent decision Q17, [confirmed](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307815388))
- Q: Does a running conversation change its first text model? → A: A call keeps the one it started with, and its start already picks the one that passed the check. In a text conversation each message picks anew, because each is a start of its own (agent decision Q18, [confirmed](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307815388))
- Q: Does a call that ends because of the text models get a spoken goodbye? → A: Yes. While the voice still works, it says one fixed sentence, in the language of the call, so that nobody is cut off in silence. It takes the place of the goodbye that a model writes, with the same time limits (Q19, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307815388))
- Q: Which existing tests may change? → A: Also those that expect an error at an end without a model, or a failed request that stays open. Both rules follow from FR-007, FR-010 and FR-011 and are now listed under *Earlier rules that this feature changes* (agent decision Q21, [confirmed](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307558161))
- Q: The whole feature needs 843 new lines instead of about 500. Should the notice and the pretended failures move to an issue of their own? → A: Yes, both move to #763, with everything that only they need. The limit for the rest is 600 new lines of product code (Q20, [answer](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307558161))

## User Scenarios & Testing

### User Story 1 - The call begins (Priority: P1)

As a caller, I want my call to begin although the voice model refuses it, so that I don't hear
silence.

**Why this priority**: Without a voice there is no call.

**Independent Test**: Use a voice model that refuses two starts, and listen to the call.

**Acceptance Scenarios**:

1. **Given** a voice model that refuses a start twice and an environment with another voice
   model, **When** a call starts, **Then** it begins with the other one, and the caller hears one
   greeting and no error.
2. **Given** the same refusals and no other voice model, **When** a call starts, **Then** User
   Story 3 applies.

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
2. **Given** a main text model without a first word after 6 seconds, **When** a caller
   asks something, **Then** the fast model answers, and the caller hears at most the usual short
   remark before.
3. **Given** a tool that already ran for this request, **When** the fast model takes over,
   **Then** it uses the result, and the tool doesn't run again.
4. **Given** a main text model that fails, **When** a voice call starts, **Then** it begins.
5. **Given** an environment without a fast model, **When** the main one fails, **Then** there is
   no second request.
6. **Given** an agent that is set to "Fast" and a fast model that fails or is too slow, **When** a
   person asks something, **Then** the main model answers in the same way.

### User Story 3 - An orderly end (Priority: P1)

As the operator of a contact center, I want a call that can't go on to come back with a clear
reason, so that my platform speaks to the caller and sends the call elsewhere.

**Why this priority**: It is what remains when the other stories can't help.

**Independent Test**: Let every model fail, start a call, and read how it ended.

**Acceptance Scenarios**:

1. **Given** that no voice model starts, or that neither text model passes the check before a
   call, **When** a call starts, **Then** it ends at once with the reason "service not available".
2. **Given** a running call, **When** its voice connection breaks, **Then** it ends with the same
   reason.
3. **Given** a running conversation, **When** both text models fail for a request, **Then** the
   person hears or reads "I could not finish that, please try again." and can ask again. **When**
   both fail for the next request too, **Then** the conversation ends with the same reason. In a
   call, the voice first says "I'm sorry, I can't help right now. Please try again later." in the
   language of the call.
4. **Given** such an end, **When** the caller's side reads it, **Then** it is an orderly end, not an
   error, and no other end has this reason.
5. **Given** such an end of a test, **When** the tester looks at Test Lab, **Then** one sentence on
   the page says that no model was available.
6. **Given** such an end, **When** the next call starts, **Then** nothing of the ended one
   occupies a place.

### User Story 4 - New calls avoid a broken model (Priority: P2)

As an operator, I want new calls to avoid a broken model and to be told about it, so that callers
don't wait for it and I can act.

**Why this priority**: Calls already go on without it, but slower and unnoticed.

**Independent Test**: Let a model fail three times, and look at the next call, the log and the alarm.

**Acceptance Scenarios**:

1. **Given** a model that failed three times in a row within one minute, **When** a new call
   starts, **Then** it uses the other model at once, without trying the broken one first.
2. **Given** a model that was avoided for a minute, **When** the next call starts, **Then** the
   model is tried again. If it works, all calls use it again; if not, the minute starts again.
3. **Given** a conversation that went on with another model, or ended because none worked, **When**
   an operator reads the log, **Then** it says what failed and what replaced it.
4. **Given** a broken model or a conversation that ended for this reason, **When** this happens,
   **Then** an alarm is raised.

### Edge Cases

- A voice start gets no answer at all: the ten seconds are over, so the other model isn't tried. The
  call ends with the reason, and the failure counts.
- The sign-in is refused: the other model uses the same sign-in, so nothing else is tried.
- The caller hangs up, or the call reaches its time limit, while another model is being tried: the
  call ends as today.
- A request has less than 6 seconds in total, such as the greeting of a text conversation: the other
  model only steps in after a failure, within the same time.
- Both models of a kind count as broken: they are tried in the usual order.
- The main model answers after the other one took over: its late answer is dropped.
- The shortening of a long conversation fails: it stays as today, because it needs the main model.
- A tool or the store of the conversations fails, not a model: nothing in this feature applies.
- The environment is restarted: the knowledge about broken models is lost, and the first calls
  find out again.

## Requirements

### Functional Requirements

**Voice model**

- **FR-001**: If both attempts of a voice start fail, the runtime MUST make one attempt with the
  other voice model of the environment, if there is one. The cases in which feature 696 makes no
  second attempt MUST NOT lead to one with the other model either.
- **FR-002**: All attempts together MUST fit in the ten seconds that a start has today.
- **FR-003** to **FR-006**: moved to PerfectThymeTech/allegro#758.

**Text model**

- **FR-007**: If a request of an agent to its text model fails, or has no first word after 6 seconds,
  the same request MUST go to the other text model once. This includes the greeting, the goodbye and
  the check of the text model before a voice call.
- **FR-008**: The other model MUST NOT take over once the first words of this answer were passed on;
  the person then hears or reads today's sentence. Tools that ran MUST NOT run again because of the
  change.
- **FR-009**: FR-007 MUST apply in both directions: the fast model steps in for the main one, and the
  main one for an agent that is set to "Fast".

**Orderly end**

- **FR-010**: If no voice model starts, a voice connection breaks, neither text model passes the check
  before a call, or both text models fail for two requests in a row, the conversation MUST end in
  an orderly way with the reason "service not available", and release its place. If a
  running call ends because of the text models, the voice MUST first say one fixed sentence in the
  language of the call, within the time limits of today's goodbye: "I'm sorry, I can't help right now.
  Please try again later." Every other end for this reason comes without a spoken sentence. Test Lab
  MUST show one sentence on the page.
- **FR-011**: The contract MUST describe this reason for the platform that handed over the call. No
  other end may have it, and a fault of the store or the configuration MUST NOT lead to it.

**Many failures**

- **FR-012**: After three failures of a model in a row within one minute, new conversations MUST use
  the other model first. After one minute, one conversation MUST try the first model again. Each
  model MUST be counted on its own, and a success MUST start its count again.

**Operators**

- **FR-013**: The log MUST have an entry for every change of a model, every model
  that counts as broken and every end for this reason, with fixed codes and without words of the call or text of the
  service. The runbook MUST explain them.
- **FR-014**: An alarm MUST be raised when a model counts as broken or a conversation ends for this
  reason. The notice on **Overview** moved to PerfectThymeTech/allegro#763.
- **FR-015**: moved to PerfectThymeTech/allegro#763.
- **FR-016**: The other voice model of an environment MUST be named in its configuration. An
  environment without one MUST keep working as today, apart from the reason of its end.

### Visual and reading order

Visual decision: Test Lab shows the sentence "The conversation ended because no model was available." as a row of the conversation, where it already says why a test ended. There is no other new element, and the reading order stays.

Diagram decision: required

### Key Entities

- **Other model**: the second voice or text model of the same environment.
- **Broken model**: a model that new calls avoid for a minute after many failures.
- **Service not available**: the reason of an end because no model worked.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In automated tests, each failure of User Stories 1 and 2 ends in a conversation
  that goes on, if the environment has another model. Before the change, each ends with an error
  or a request that isn't finished.
- **SC-002**: In automated tests, a call with a voice model that refuses twice is ready with the other
  one within the ten seconds of a start.
- **SC-003**: In automated tests, every conversation that ends because of its models has the reason
  "service not available", and no other one has it.
- **SC-004**: In automated tests, a new call tries the other model first until the minute of the
  broken one is over.
- **SC-005**: moved to PerfectThymeTech/allegro#763.
- **SC-006**: Every existing test of starts, answers and ends passes unchanged, except those that
  state a rule named under *Earlier rules that this feature changes*.

## Assumptions

- The same voices exist for both voice models, so the caller keeps the chosen voice.
- There is no connector yet (PerfectThymeTech/allegro#730). This feature only provides the reason.
- One copy of the service runs today, so it can count failures on its own.
- Judges, simulated callers and the shortening of a long conversation keep the main model.

## Out of scope

- The new start of a voice that breaks during a call, and everything it needs to know
  (PerfectThymeTech/allegro#758).
- A recorded last sentence, on purpose: the platform of the contact center speaks to the
  caller (PerfectThymeTech/allegro#730).
- The notice on **Overview** and the pretended failures in Test Lab (PerfectThymeTech/allegro#763).
- A second region (PerfectThymeTech/allegro#732) and a failing database.
- A connector that sends the call elsewhere.
- A third model of a kind.
- A change of the voice model during a running call.
