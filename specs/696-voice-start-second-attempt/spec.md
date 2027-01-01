# Feature Specification: A refused voice start gets a second attempt

**Issue**: [#696](https://github.com/PerfectThymeTech/allegro/issues/696)

**Observed behavior**: On 1 January 2027, between 13:39 and 14:40 UTC, the voice service
refused 13 of 97 starts of a voice session in `int` with the code `model_not_deployed`. The
deployment existed, and the next start a few seconds later worked. The caller got an error
instead of a greeting, because the runtime makes only one attempt. It happened with
GPT-Live 1.1 only; GPT-Live 1 had no refusal in 198 starts.

**Expected behavior**: If the service refuses a start before the session has begun, or the
connection breaks before that, the runtime tries once more within the time that a start has
today. The caller only notices a slightly later greeting.

```sdd-scope
{
  "repair": true,
  "expected": "A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.",
  "source": {
    "kind": "contract",
    "revision": "commit:66caffc04bce40d15a38a5b0bafd120083a17349",
    "reference": "specs/002-multimodal-agent-management/contracts/conversation.md#phase-aware-deadline-policy",
    "authority": "The implemented contract of feature 002 gives everything before a voice call is ready one fixed time limit, which a second attempt must keep. FR-027 of feature 001 allows automatic retries within this limit. Both predate the gate ledger. Issue 696 asks for the second attempt."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Calls that end with an error today can begin, and operators see a new entry in the log."},
    "intentChanged": {"value": "yes", "fact": "No earlier spec asks for a second attempt of a voice start; two existing tests even expect exactly one connection."},
    "interaction": {"value": "no", "fact": "No page, text or control changes. The greeting only comes a little later after a refused start."},
    "interface": {"value": "yes", "fact": "The log gets a documented entry for a start that needed the second attempt. Messages between browser, console and runtime stay."},
    "data": {"value": "yes", "fact": "The stored record of a running call can hold two voice starts, and the first must be settled before the second begins. Its fields stay."},
    "access": {"value": "no", "fact": "Sign-in, roles and permits are untouched, and a refused sign-in gets no second attempt."},
    "security": {"value": "no", "fact": "The second attempt uses the same address, identity and checks of the answer as the first."},
    "privacy": {"value": "no", "fact": "The same instructions go to the same voice service, and the log gets only fixed codes."},
    "breaking": {"value": "no", "fact": "The stored record keeps its form, and the version before this change must still be able to read it (FR-009)."},
    "destructive": {"value": "no", "fact": "Nothing stored is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the single attempt."}
  }
}
```

Acceptance scenarios: User Story 1 covers a start that works at the second attempt or fails twice, User Story 2 the cases without a second attempt, and User Story 3 the log.

**Feature Branch**: `copilot/fix-voice-call-retry-issue` | **Created**: 2027-01-01 | **Status**: Draft

**Input**: "A voice call fails when the voice service refuses the first start, because there is no second attempt"

**Builds on**: the [time limit of a start](../002-multimodal-agent-management/contracts/conversation.md#phase-aware-deadline-policy)
in the contract of feature 002 and FR-027 of
[feature 001](../001-call-center-agents/spec.md), which allows retries within this limit.

**Exception from an earlier rule**: By the contract of feature 002, only the service's message
that a session is closed proves the end of a voice start, and an earlier one must be closed
before the next. A refused start or a broken connection never gets this message. Feature 008
(FR-016) allows an unconfirmed end only when the call is released. For the first of two
attempts, @marvinbuss [decided](https://github.com/PerfectThymeTech/allegro/pull/697#issuecomment-8283848562)
that the second may begin without it (Q3, FR-004 and FR-007). Everything else in both rules
stays.

## Clarifications

### Session 2027-01-01

Answers of @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/697#issuecomment-8283848562) to the questions P697C1:

- Q: Should every refusal by the voice service get a second attempt, except a refused sign-in? → A: Yes, every refusal except a refused sign-in, also too many requests and faults of the service (Q1, FR-001 and FR-002).
- Q: How long should the runtime wait before the second attempt? → A: One second. Most refusals in `int` came within about half a second and looked random, so a longer pause would gain nothing (Q2, FR-003).
- Q: May the second attempt begin although the service never confirmed the end of the first one, with the log entry about the second attempt as the only record of that? → A: Yes, and the call then ends as normal in the log (Q3, FR-004 and FR-007).
- Also decided there: no setting for the pause or the number of attempts; both are fixed.

Decision of @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/697#issuecomment-8285905629) on a finding of the spec review:

- Q: Must a page that is closed while the voice call is starting prevent the second attempt? → A: No. Only an end that the runtime already knows prevents it, or a cancelled start. The runtime notices a page that is closed during the start after the start, as it does today with the single attempt. This costs at most one short voice session that nobody hears, and the cleanup ends it (FR-002, US2/AC3 and SC-002).

## User Scenarios & Testing

### User Story 1 - The call begins after a short fault (Priority: P1)

As a caller, I want my call to begin although the voice service refused its first start, so
that one short fault doesn't end the call before it begins.

**Why this priority**: It is the repair.

**Independent Test**: Use a voice service that answers the first start with an error and
accepts the second one. Start a voice conversation and hear the greeting.

**Acceptance Scenarios**:

1. **Given** a service that refuses the first start and accepts the second, **When** a voice
   conversation starts, **Then** it begins, and the caller hears one greeting and no error.
2. **Given** a connection that breaks before the session has begun, **When** the second
   attempt works, **Then** the conversation begins in the same way.
3. **Given** a service that refuses both attempts, **When** a voice conversation starts,
   **Then** the caller gets the same error as today, there is no third attempt, and the
   person can start again as today.
4. **Given** a simulated caller whose voice is refused at first, **When** the second attempt
   works, **Then** the simulated call goes on.

### User Story 2 - No second attempt where it could do harm (Priority: P1)

As a caller, I never want to hear anything twice, and as an operator, I don't want attempts
that can't help.

**Why this priority**: Without these limits, the repair could cause new faults.

**Independent Test**: Cause each of the cases below and count the attempts.

**Acceptance Scenarios**:

1. **Given** a refused sign-in, **When** a voice conversation starts, **Then** there is only
   one attempt.
2. **Given** an answer that is invalid or confirms other settings than requested, **When** a
   voice conversation starts, **Then** there is only one attempt.
3. **Given** a start whose time is over or that was cancelled, or a call that the runtime
   already knows to have ended, **When** the first attempt fails, **Then** there is no second
   one.
4. **Given** a session that has begun, **When** its connection breaks, **Then** the call ends
   as today, without a new start.

### User Story 3 - Operators see unreliable voice models (Priority: P2)

As an operator, I want to see which starts needed the second attempt, so that I notice an
unreliable voice model although its calls work.

**Why this priority**: The second attempt would otherwise hide the fault.

**Independent Test**: Cause a start that needs the second attempt and read the log.

**Acceptance Scenarios**:

1. **Given** a start that worked at the second attempt, **When** an operator reads the log,
   **Then** it shows this and the fixed code of the first failure, without text from the
   service, and the end of the call is logged as usual.
2. **Given** a start whose two attempts failed, **When** an operator reads the log, **Then** it
   has the failure entries of today and also shows that there was a second attempt.
3. **Given** a start that worked at once, **When** an operator reads the log, **Then** there is
   no entry about a second attempt.

### Edge Cases

- The service doesn't answer until the time of the start is over: there is no time left, so
  there is no second attempt.
- Less than the pause of one second is left: there is no second attempt, and the start fails
  with the reason of the first.
- The first connection can't be closed: there is no second attempt.
- The runtime learns between the two attempts that the call has ended, or the start is
  cancelled: there is no second attempt, and the call ends as today.
- The person closes the page while the call is starting: the runtime notices it after the
  start, as today. Until then a second attempt can still be made. If its session begins, nobody
  hears it, and the cleanup ends it.
- The call ends, or the start is cancelled, once the second attempt is recorded but before it is
  sent: it isn't sent, and the test is released as after every other failed start.
- The runtime can't record the second attempt: it isn't sent, and the start fails.
- The session begins, but the runtime can't record that: no second attempt, as the session
  has begun.

## Requirements

### Functional Requirements

- **FR-001**: If the service refuses a voice start before the session has begun, or the
  connection can't be opened or breaks before that, the runtime MUST make exactly one more
  attempt. Every refusal counts except a refused sign-in, also too many requests, a fault of
  the service and a code that the runtime doesn't know.
- **FR-002**: There MUST NOT be a second attempt after a refused sign-in, an invalid or
  changed answer, the end of the start's time, for a call that the runtime already knows to have
  ended or whose start was cancelled, or once the session has begun. A page that is closed
  during the start is noticed after the start, as before.
- **FR-003**: Both attempts together MUST fit in the time that one start has today, at most
  ten seconds. The runtime MUST wait one second before the second attempt. If less time than
  that is left, there MUST NOT be a second attempt.
- **FR-004**: Each attempt MUST be recorded before it is sent. The first one MUST be settled,
  and its connection closed, before the second is sent. It is settled without the service's
  confirmation that it ended.
- **FR-005**: If the second attempt fails too, the caller's error, the release of the test
  and the failure entries in the log MUST be as today.
- **FR-006**: The log MUST show each start that needed a second attempt, whether it worked,
  and the fixed code of the first failure. It MUST NOT contain text from the service. The
  runbook MUST explain the entry.
- **FR-007**: The entry of FR-006 MUST be the only record for operators that the end of the
  first attempt wasn't confirmed. If the second attempt worked, the end of the call MUST be
  logged as it is for a start that worked at once.
- **FR-008**: The same rules MUST apply to the voice of a simulated caller.
- **FR-009**: The version before this change MUST still be able to read the stored records
  of running calls.

### Key Entities

- **Voice start**: everything from the request for a voice session until it has begun or
  failed. It has one time limit and one or two attempts.
- **Attempt**: one connection to the voice service with one request for a session. It is
  recorded before it is sent and settled when it is over.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In automated tests, every start that is refused once, or whose connection
  breaks once, begins within the ten seconds. Before the change, each of them fails.
- **SC-002**: In automated tests, no start makes more than two attempts, and every case in
  which FR-002 rules out a second attempt makes exactly one. A page that is closed during the
  start isn't such a case.
- **SC-003**: Every start with a second attempt has exactly one entry about it in the log.
- **SC-004**: All existing tests of voice starts pass unchanged, except two that expect a
  single connection: one after a connection that can't be opened, one after a refusal.

## Assumptions

- A second attempt is meant for a short fault. If the first attempt used up the whole time,
  nothing is left to repair.
- The last call in Service health counts a start once, with its final result.
- A start that works at the second attempt has no failure entry. Its own entry names the
  first failure.
- The fixed code of the service, such as `model_not_deployed`, is not text from the service.
  The log already contains it today.

## Out of scope

- Choosing another voice model, a setting for the pause or the attempts, and more than two
  attempts.
- Running sessions that lose their connection.
- PerfectThymeTech/allegro#695, which goes back to GPT-Live 1 in `int`.
