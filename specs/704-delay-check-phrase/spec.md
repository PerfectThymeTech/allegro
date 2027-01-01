# Feature Specification: The voice service no longer asks for "let me check"

**Issue**: [#704](https://github.com/PerfectThymeTech/allegro/issues/704)

**Observed behavior**: In the round of 1 January 2027 with GPT-Live 1.1 (20 recorded calls in
`int`), the voice announced a check before about 39 of 50 answers, such as "I'll double-check
that for you." In one long call it did so before all eight. Issue 674 allows at most a third.
The finished answer has to wait until this sentence is over: without a handover, half of the
answers came within 3.7 seconds instead of 2.5.

**Expected behavior**: The voice service waits 0.8 seconds before it asks the voice for such a
sentence. The quiet note that the runtime already sends with every request then cancels it. If
the service doesn't know this setting, calls still begin, without it.

**Cause**: The voice service itself asks the voice for a short spoken acknowledgement of each
request, by default at once. A quiet note cancels one that is still pending, but ours always
comes too late. The voice text can't prevent the sentence, because the voice doesn't decide it.

```sdd-scope
{
  "repair": true,
  "expected": "Every voice session is started with a wait of 0.8 seconds before the automatic acknowledgement. If the service refuses a start because of this setting, the second attempt and all later starts of this replica go without it, and the log shows it.",
  "source": {
    "kind": "spec",
    "revision": "commit:c19202f1c40c46985feb13f2228bff47cc715fc7",
    "reference": "specs/674-varied-first-words/spec.md#FR-002",
    "authority": "The approved and merged spec of issue 674 allows words about checking only before a lookup, once in a while and never twice in a row; its SC-001 sets the limit of a third. The last round shows them before about 39 of 50 answers."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear fewer announcements of a check, and operators see in the log that the setting was refused."},
    "intentChanged": {"value": "yes", "fact": "No earlier spec asks for a wait before the acknowledgement, and issue 696 sends the same request in both attempts."},
    "interaction": {"value": "no", "fact": "No page, text or control changes. The switch Quiet update on delegation stays as it is."},
    "interface": {"value": "yes", "fact": "The request that starts a voice session gets one more setting, and the log can name its refusal. Messages between browser, console and runtime stay."},
    "data": {"value": "no", "fact": "No stored field or format changes. A replica remembers a refusal only while it runs."},
    "access": {"value": "no", "fact": "Sign-in, roles and permits are untouched."},
    "security": {"value": "no", "fact": "Address, identity and the check of the voice, instructions and model in the service's answer stay the same."},
    "privacy": {"value": "no", "fact": "The setting is a fixed number, and the log gets only fixed codes, no text from the service."},
    "breaking": {"value": "no", "fact": "A service that refuses the setting gets the same request as today in the second attempt."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted or changed."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the immediate acknowledgement."}
  }
}
```

Acceptance scenarios: User Story 1 covers calls with the quiet note on and off, User Story 2 a service that refuses the setting, and User Story 3 the log.

Diagram decision: not required

Visual decision: No mockup. No page, text or control changes.

**Feature Branch**: `copilot/fix-redundant-check-voice-prompts` | **Created**: 2027-01-01 | **Status**: Draft

**Input**: "[Bug]: The voice says 'let me check' before most answers, because the service asks for it"

**Restores**: FR-002 of [specs/674-varied-first-words](../674-varied-first-words/spec.md): words
about checking only once in a while.

**Builds on**: the second attempt of
[specs/696-voice-start-second-attempt](../696-voice-start-second-attempt/spec.md). Its rules
stay; only the content of the second attempt can now differ.

## Clarifications

### Session 2027-01-01

Answers of @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292581112) to the questions P706C1:

- Q: Should a refusal count as caused by the new setting if the service only calls the request invalid and doesn't say which part? → A: Yes. It counts if the service names the setting, or calls the request invalid without naming another part (Q1, FR-003 and FR-004).
- Q: Should a call begin if the service accepts the start but doesn't confirm the 0.8 seconds, or confirms another time? → A: Yes, in both cases. The log shows with a fixed code that the setting wasn't confirmed, and later calls still ask for it (Q2, FR-006 and FR-007).
- Also decided there: what matters most is that a voice call never fails because of this setting, whatever the service answers. Each possible answer gets a test: confirmed, left out, confirmed with another time, refused by name, and refused without a name (FR-005 and SC-002).

Settled by the agent after round 1:

- Q: What is another reason if the service names no part? → A: A known code with its own cause, such as a model that isn't deployed or too many requests, and a connection that breaks. An unknown code that only calls the request invalid counts as caused by the setting, because giving up the setting costs less than failed calls. (agent decision Q4)
- Q: What if the service reports a time for a start that had no setting, for example its default? → A: The call begins without an entry in the log, because nothing was asked for. (agent decision Q5)

Answer of @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292725546) to the question P706C2, which also confirms Q4 and Q5:

- Q: Should the second attempt of a voice start go without the setting, whatever the first one failed for, until the service has accepted the setting once on this replica? → A: Yes. After the first acceptance, the rule from the issue applies, and a start that is refused for another reason keeps the setting. There are still at most two attempts. One gap is accepted: if the service refuses the setting, the first call of a restarted replica fails if its second attempt is then refused at random (Q3, FR-004, FR-005 and FR-008).

Settled by the agent after round 2:

- Q: What if the service refuses the setting only after it has accepted it on this replica? → A: The rule that Q3 confirms for this time stays as it is. A refusal that the runtime recognizes turns the setting off. Two rare cases remain, and both are named under Edge Cases, because a service that takes back a setting between two calls is unlikely. (agent decision Q6)

## User Scenarios & Testing

### User Story 1 - The answer comes without an announcement (Priority: P1)

As a caller, I want the answer itself and not "let me check" before nearly every one.

**Why this priority**: It is the repair, and it is the clearest sign left that a machine speaks.

**Independent Test**: Start a voice conversation with a stand-in for the voice service and read
what it is asked for. After the deployment to `int`, count the announcements in recorded calls.

**Acceptance Scenarios**:

1. **Given** a voice conversation, **When** its session is started, **Then** the service is
   asked to wait 0.8 seconds before an automatic acknowledgement.
2. **Given** the switch "Quiet update on delegation" is on, **When** the voice hands over a
   request, **Then** the quiet note goes out at once, as today, and cancels the acknowledgement.
3. **Given** the switch is off, **When** the voice hands over a request, **Then** no quiet note
   goes out, and the service asks for the acknowledgement after 0.8 seconds unless an answer or
   remark came first.
4. **Given** a caller who reports a leak, **When** the voice reacts by itself, **Then** words such
   as "Oh no, a leak." stay possible, and the remarks during a longer wait keep their times.

---

### User Story 2 - Calls begin even if the service doesn't know the setting (Priority: P1)

As a caller, I want my call to begin whether or not the voice service knows this setting.

**Why this priority**: Microsoft doesn't list the setting and says that unknown ones are refused.
Without this story, the change could stop every voice call.

**Independent Test**: Use a stand-in that refuses the setting, start two calls, and read what
each attempt asked for.

**Acceptance Scenarios**:

1. **Given** a service that refuses a start and names the setting, **When** a voice conversation
   starts, **Then** the second attempt goes without it, and the call begins.
2. **Given** a replica whose service has refused the setting, **When** the next call starts,
   **Then** its first attempt already goes without the setting.
3. **Given** a replica whose service has accepted the setting once, **When** a start is refused for
   another reason, such as a model that isn't deployed, **Then** its second attempt still has the
   setting, and so do later calls.
4. **Given** a replica that was restarted, **When** the first call starts, **Then** the setting is
   tried again.
5. **Given** a service that calls the request invalid and names no part of it, **When** a voice
   conversation starts, **Then** everything is as in scenarios 1 and 2.
6. **Given** a service that accepts the start and confirms the setting, leaves it out of its answer
   or confirms another time, **When** a voice conversation starts, **Then** the call begins at the
   first attempt, and later calls still ask for the setting.
7. **Given** a replica whose service has not yet accepted the setting, **When** the first attempt
   of a start fails for another reason, **Then** the second attempt goes without the setting, and
   the next call asks for it again.

---

### User Story 3 - Operators see that the setting is refused (Priority: P2)

As an operator, I want to see that the service refused the setting, so that I don't look for an
effect that can't be there.

**Why this priority**: Calls go on without the setting, so nobody would notice otherwise.

**Independent Test**: Cause such a refusal and read the log.

**Acceptance Scenarios**:

1. **Given** a start that was refused because of the setting, **When** an operator reads the log,
   **Then** it shows this with a fixed code and without text from the service.
2. **Given** a start that was refused for another reason, **When** an operator reads the log,
   **Then** the entries are as today.
3. **Given** a call that began although the service left the setting out of its answer or
   confirmed another time, **When** an operator reads the log, **Then** it shows with a fixed code
   that the setting wasn't confirmed.

### Edge Cases

- The service refuses the setting in a form that the runtime doesn't recognize: the second attempt
  goes without it, so calls still begin. The replica doesn't remember this, so every call begins
  about a second later, and the log shows a second attempt for each.
- The first attempt is refused because of the setting, and the second is refused at random: this call
  fails, as accepted in Q3. The replica leaves the setting out from then on.
- The service refuses the setting although it had accepted it before: FR-003 applies. If the first
  attempt had failed at random and the second is refused like this, this call fails, and the replica
  leaves the setting out from then on.
- The service first accepts the setting and later refuses it in a form that the runtime doesn't
  recognize: both attempts have the setting, so calls fail until the replica is restarted. The
  runbook says so.
- There is too little time left for a second attempt: this call fails, and the replica still
  leaves the setting out from then on.
- Several calls start at the same time on a replica, and each is refused: each makes its own
  second attempt without the setting.
- The service refuses the request as invalid and names another part of it, such as the voice: that is
  another reason. So is a known code with its own cause, such as a model that isn't deployed or too
  many requests, even if the service names no part.
- The connection breaks before the service answers: that is another reason too.
- The service confirms a time although the request had no setting, for example its default: the
  call begins as usual, without an entry in the log.
- The service confirms another voice, model or text than requested: the start fails as today.

## Requirements

### Functional Requirements

- **FR-001**: Each voice start MUST ask the service to wait 0.8 seconds before an automatic
  spoken acknowledgement, unless FR-003 applies. The time is fixed and isn't a setting.
- **FR-002**: The quiet note MUST go out as today: at once with each handed-over request when the
  switch is on, and not at all when it is off.
- **FR-003**: If the service refuses a start because of this setting, the second attempt MUST go
  without it. From then on, all voice starts of this replica MUST go without it until the
  replica is restarted. This also holds if this start gets no second attempt or fails. A refusal
  counts as caused by the setting if the service names it, or if the service calls the request
  invalid without naming another part.
- **FR-004**: If the first attempt fails for another reason, the second MUST keep the setting if
  the service has accepted it once on this replica, and MUST go without it otherwise. In both
  cases later starts MUST still ask for it. Another reason is another named part, a known code
  with its own cause, or a connection that breaks. The service has accepted the setting once a
  session that asked for it has begun.
- **FR-005**: A voice call MUST NOT fail because of this setting, whatever the service answers. The
  only accepted exceptions are a start whose first attempt is refused because of the setting and
  whose second attempt fails for another reason, and a service that refuses the setting only
  after it has accepted it on this replica, as described under Edge Cases.
- **FR-006**: If the service accepts a start but leaves the setting out of its answer or confirms
  another time, the call MUST begin, and later starts MUST still ask for the setting. All other
  parts of the answer MUST be checked as strictly as today.
- **FR-007**: The log MUST show with one fixed code that a start was refused because of this
  setting, and with another one that it wasn't confirmed. It MUST NOT contain text from the
  service, which the runtime reads only to recognize the refusal. The runbook MUST explain both.
- **FR-008**: The rules of issue 696 MUST stay: at most two attempts, one second between them,
  both within ten seconds, and no second attempt after a refused sign-in or an invalid answer.
- **FR-009**: The voice text, the voice's own short reactions and the remarks during a longer
  wait MUST NOT change.
- **FR-010**: The same rules MUST apply to the voice of a simulated caller.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In automated tests, the first attempt of every voice start asks for the 0.8 seconds,
  except after a refusal of this setting.
- **SC-002**: Automated tests cover each answer of the service, and the call begins in all of them:
  at the first attempt if the setting is confirmed, left out or confirmed with another time, and
  at the second if it is refused by name or without a name. After a refusal, every later call of
  the replica begins at its first attempt.
- **SC-003**: In automated tests, a start that is refused for another reason asks for the setting
  in both attempts if the service has accepted it before, and only in the first one otherwise.
- **SC-004**: In a recorded run with the usual 20 callers in `int`, at most a third of the answers
  announce a check, and the first sound comes within 2 seconds in 90 % of the turns.
- **SC-005**: In the same run, half of the answers without a handover come in less than 3.7
  seconds and 90 % in less than 5.3, the values of the last round. The targets of issue 596
  remain 2.5 and 4 seconds.

## Assumptions

- SC-004 and SC-005 are measured after the deployment to `int` and before a release beyond it, as
  in issue 698. They need a service that accepts the setting. If it refuses it, calls work as
  today, the announcements stay, and the log says why.
- The voice may still say by itself that it checks something. The setting only stops the
  sentence that the service asks for.
- 0.8 seconds is what the guide of OpenAI recommends and the longest time that its reference allows.
- A replica that is restarted tries the setting again, so the first call on it can begin about a
  second later while the service still refuses it.
- The service checks the setting only when a session starts. Microsoft's reference says that an
  error at the start prevents the session, so a refusal after that isn't expected.
- Each environment has one replica of the runtime.

## Out of scope

- The reply timing of the voice, which could be tried in the same way later.
- A switch or a setting for the 0.8 seconds.
- Changes to the voice text, the quiet note or the remarks during a wait.
