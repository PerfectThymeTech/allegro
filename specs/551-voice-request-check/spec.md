# Feature Specification: In voice calls, every request with words reaches an agent

**Issue**: [#551](https://github.com/PerfectThymeTech/allegro/issues/551)

**Observed behavior**: In voice calls, about every third request never reaches an
agent. The caller says "I have a problem with an invoice", hears that Allegro is
checking, and nothing follows. The same words in a text chat get an answer or a
question in about 3 seconds.

**Expected behavior**: The active agent gets every voice request that has words,
together with the shared history, as in a text chat. It answers, asks back in its own
words or hands over.

**Cause**: Before each voice request, an extra model call judges whether the caller's
words are unambiguous. If it says no, no agent runs. The voice model only gets "Please
clarify your request.", often doesn't say it and talks about checking instead. Nothing
of this is in the shared history, so the next request starts from the same point.

**Evidence** from the issue, `int` since 28 December 2026:

| Result | Voice requests |
| --- | --- |
| An agent worked on it | 11 |
| Stopped before any agent saw it | 6 |

One of the six is from a person, who stayed with Routing for 1:47 minutes and then
hung up. In the six calls, the check alone took 2.4 to 3.6 seconds. Every other voice
request waits for it too.

```sdd-scope
{
  "repair": true,
  "expected": "In a voice call, every request with words reaches the active agent with the shared history and without an extra model call before it. Only a request without words is answered with the request to repeat it, and then no agent runs.",
  "source": {
    "kind": "contract",
    "revision": "4e3545991673a764baa4773defd8b6ea20421c10",
    "reference": "specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling",
    "authority": "Step 4 of the implemented contract of feature 007: the work item runs on the active agent with the shared history. It details FR-012 of 007, which forbids rejecting a voice request as unclear only because it is not self-contained. Step 3 also names the check that issue 551 removes."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers get the agent's own question or answer where a fixed sentence came before."},
    "intentChanged": {"value": "yes", "fact": "The last sentence of FR-012 of feature 007 asks for a check of whether a voice request is clear. Issue 551 removes this check."},
    "interaction": {"value": "no", "fact": "No control, page text or layout changes. Only what a caller hears in a voice call changes."},
    "interface": {"value": "no", "fact": "Messages, fields, log codes and settings stay the same."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "The check never allowed an action. The checks of permissions, work limits and confirmations stay."},
    "privacy": {"value": "no", "fact": "The caller's words go to the same model as before, once less. Nothing new is stored or logged."},
    "breaking": {"value": "no", "fact": "Existing versions and settings work as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-voice-call-extra-check` | **Created**: 2026-12-29 | **Status**: Draft

**Input**: "In voice calls, an extra check stops requests before an agent sees them"

**Restores**: FR-012 and FR-011 of
[specs/007-shared-conversation-history](../007-shared-conversation-history/spec.md).
Its last sentence, which asks for the check, no longer applies.

Acceptance scenarios: User Story 1 has the vague request, the request without an extra model call and the shared history, User Story 2 the request without words.

## User Scenarios & Testing

### User Story 1 - A vague request reaches an agent (Priority: P1)

As a caller, I want Allegro to deal with what I said, also if I said it vaguely, so
that the call goes on.

**Why this priority**: Without it, about every third voice request leads nowhere.

**Independent Test**: Say something vague as the first request of a voice call and
check that Routing gets it.

**Acceptance Scenarios**:

1. **Given** a vague first request in a voice call, **When** it reaches the runtime,
   **Then** Routing gets it with the shared history, and its question or answer goes
   to the voice model.
2. **Given** a voice request with words, **When** it reaches the runtime, **Then** the
   first model call for it is the one of the active agent.
3. **Given** an agent that asked a question, **When** the caller replies, **Then** the
   agent gets the reply together with its own question.
4. **Given** a request of which only a part was transcribed in time, **When** the
   agent gets it, **Then** the history marks it as partial, as today.
5. **Given** a request that an agent worked on, **When** the log is read, **Then**
   `test.delegation` says `ready`.

---

### User Story 2 - A request without words (Priority: P2)

As a caller, I want to be asked again if none of my words arrived.

**Why this priority**: It works today and must stay.

**Independent Test**: Send a voice request without any transcribed words and check that
no model is called.

**Acceptance Scenarios**:

1. **Given** a request without transcribed words after the existing wait, **When** it is
   handled, **Then** the voice model gets "Please clarify your request.", no agent runs
   and `test.delegation` says `invalid_input`, as today.

### Edge Cases

- The words arrive during the existing wait: they count, as today.
- Only spaces were transcribed: this is a request without words, as today.
- The caller's words were already used for an earlier request, and none came since:
  this is a request without words, as today.
- A very long conversation is condensed before the agent answers: this stays, as in a
  text chat. It makes the history fit and doesn't judge the request.
- The work reaches its limits: they stay as they are. A voice request has one more of
  its eight steps for the agents, because the check used one.

## Requirements

### Functional Requirements

- **FR-001**: The active agent MUST get every voice request that has transcribed words,
  with the shared history. Nothing MUST judge before that whether the words are clear.
- **FR-002**: No extra model call MUST run for a voice request before the active agent.
  There MUST be no replacement for the check: no dispatch step and no new setting.
- **FR-003**: A request without transcribed words after the existing wait MUST be
  answered with "Please clarify your request.", without an agent and without a model
  call. This sentence MUST NOT be used for any other request.
- **FR-004**: The question or answer of the agent MUST be in the shared history, and a
  transcript that hasn't caught up MUST be marked as partial, both as today.
- **FR-005**: `test.delegation` MUST say `ready` for every request that an agent worked
  on, and `invalid_input` for a request without words.
- **FR-006**: The instructions of the agents, the transcription wait, the work limits
  and the settings MUST stay as they are.
- **FR-007**: The maintained documentation MUST no longer describe the check.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In the automated tests, a vague first request in a voice call reaches
  Routing with exactly one model call. Before the change it fails.
- **SC-002**: In the automated tests, a request without words causes no model call.
- **SC-003**: In `int`, no voice request with words ends with `invalid_input` after the
  next deployment. The six of 17 in the issue are the baseline.

## Assumptions

- Azure still has to be reviewed for structured output before the runtime starts. Nobody
  asked to change this start condition, although the check was the reason given for it.
- `docs/capacity.md` isn't on the issue's list, but still announces a new measurement of
  unclear requests. It gets a note that the check is gone. Dated results, such as the
  acceptance report of feature 008, stay unchanged.
- A request that fails before an agent starts, for example because the call ends, keeps
  its log entry of today.

## Out of scope

- How the voice model announces an answer or passes on a question (issue #542, pull
  request #546).
- A dispatch step, other instructions for agents and other wait times.
