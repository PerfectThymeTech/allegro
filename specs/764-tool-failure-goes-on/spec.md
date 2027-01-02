# Feature Specification: A tool that fails doesn't end the conversation

**Issue**: [#764](https://github.com/PerfectThymeTech/allegro/issues/764)

**Observed behavior**: An agent calls a tool that is down, answers with an error or needs more
than 10 seconds. The whole conversation then fails: a voice call closes with the code 4502, and
a text message gets no answer.

**Expected behavior**: The agent learns that the tool gave no answer, tells the caller in a
natural way and goes on with everything else. The next question with the same tool works again.

**Cause**: The runtime tells the agent only about calls of console tools that were refused.
Every other failure ends the work. A call without a result also stays open on purpose, so that
no tool runs twice. Every later call of any tool in the conversation is therefore refused, even
if the tool only reads.

**Effect**: No agent in `int` has a tool yet, so no caller has met this. It becomes real with
the MCP servers from the console ([#723](https://github.com/PerfectThymeTech/allegro/issues/723)),
which are merged.

```sdd-scope
{
  "repair": true,
  "expected": "A tool call that fails or takes too long never ends the conversation. The agent is told that there is no result, answers in time and goes on. A tool that only reads can be called again in the same conversation.",
  "source": {
    "kind": "manual",
    "revision": "cea271b1b6591ad0c77be3f44bb4e02245ef9a76",
    "reference": "docs/acceptance/requirements.md#L60",
    "authority": "The line lists SC-010 of feature 001, outage, overload and failure: when a tool is unavailable, the declared outcome comes within ten seconds and nothing is done twice. User Story 5, scenario 3, asks for a failure explanation to the caller. That feature predates the gate ledger, so its spec can only be cited through this list. Issue 764 asks for the same and replaces the rule in the chapter on tools of servers from the console, where a time limit or an unknown outcome ends the turn. That chapter changes with this repair, so it is not the cited source."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers and text users get an answer where the conversation failed before."},
    "intentChanged": {"value": "yes", "fact": "The documented rule that a time limit or an unknown outcome ends the turn is replaced, and a limit of 15 seconds for all calls of one answer is new."},
    "interaction": {"value": "no", "fact": "No page, control or layout changes. What the agent says about the failed tool is its own wording."},
    "interface": {"value": "no", "fact": "No message, field or error code of the endpoints changes. Clients only get the normal answer instead of the error."},
    "data": {"value": "no", "fact": "No stored field or format changes. An open attempt of a tool that only reads is closed with the field that exists for this."},
    "access": {"value": "no", "fact": "Sign-in, roles, assignments and permissions of tools are untouched."},
    "security": {"value": "no", "fact": "Every check before a call stays, and a refused call stays refused. The agent gets a fixed sentence and no text from the failed tool; of a refused call it hears only that it isn't allowed, never why or by which rule. A tool that changes something is still never called again while its outcome is unknown."},
    "privacy": {"value": "no", "fact": "Records and log keep the content they have today."},
    "breaking": {"value": "no", "fact": "Existing clients, settings and published versions work as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-tool-failure-conversation` | **Created**: 2027-01-02 | **Status**: Draft

**Input**: "A tool that fails or is too slow ends the whole conversation"

**Restores**: SC-010, as listed in [the requirements](../../docs/acceptance/requirements.md), and User
Story 5, scenario 3, of [specs/001-call-center-agents](../001-call-center-agents/spec.md): a caller
whose tool is unavailable gets an explanation or an alternative within ten seconds. The chapter
[Tools of servers from the console](../../docs/conversation-endpoints.md#tools-of-servers-from-the-console)
says otherwise for a time limit and an unknown outcome, and changes with this repair.

Diagram decision: not required

## Clarifications

### Session 2027-01-02

Answers by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/776#issuecomment-8312193895) to the list P764C1.

- Q1: How many seconds always stay free for the agent's answer? → A: 5 seconds. Measured in
  `int`: an answer without a handover starts after 2.1 seconds in half of the cases and after
  3.5 seconds in 90 %. (FR-006)
- Q2: Does the conversation also go on after a refused call or unusable inputs, for every kind
  of tool? → A: Yes. Of a refused call the agent hears only that it isn't allowed, never why or
  by which rule. (FR-001, FR-002)
- Q3: May the agent still use tools that only read while it isn't clear whether a change
  worked? → A: No, all tools stay blocked in this conversation, as today. (FR-003, FR-005)
- Size: at most 250 new lines of product code instead of the 120 of the issue, counted file by
  file in the plan. If it gets larger, the plan says what could be left out. (SC-004)
- [#757](https://github.com/PerfectThymeTech/allegro/pull/757): a request that no model answers
  is something else than a tool that fails. (FR-011)
- Q4: Does a call that worked count when the same call may be made only twice? → No, only failed
  calls count. The issue limits how often a failure is repeated. (FR-004) (agent decision Q4)

## User Scenarios & Testing

Acceptance scenarios: the numbered cases under the three user stories cover a failed call by voice and text, the time limits, and tools that change something.

### User Story 1 - The conversation goes on (Priority: P1)

As a caller, I want the agent to tell me when it can't look something up, so that I'm not cut
off and can still get help with everything else.

**Why this priority**: It is the reported fault. One broken tool ends the call for the caller.

**Independent Test**: Let a tool time out, answer with an error or be unreachable, by voice and
by text. Then ask again with the tool working.

**Acceptance Scenarios**:

1. **Given** a voice call and a tool that times out, answers with an error or can't be reached,
   **When** the agent calls it, **Then** the agent answers without the result and the call
   stays open.
2. **Given** a text conversation and the same three failures, **When** the agent calls the
   tool, **Then** the user gets an answer instead of an error.
3. **Given** a tool that only reads and failed in an earlier answer, **When** the caller asks
   again and the tool works, **Then** the agent answers with its result.
4. **Given** a tool that only reads and failed in this answer, **When** the agent makes the
   same call again, **Then** the call is made once more. A third time it isn't made, and the
   agent is told that there is no result.
5. **Given** a call that is refused, or inputs that can't be used, **When** the agent makes this
   call with any kind of tool, **Then** the conversation goes on. Of a refused call the agent
   hears only that it isn't allowed.
6. **Given** a failed call, **When** a person looks at the trace in Test Lab, the records or the
   log, **Then** the failed call is there as today.

---

### User Story 2 - The answer comes in time (Priority: P1)

As a caller, I want an answer even if tools are slow, so that I don't wait for nothing.

**Why this priority**: Without a shared limit, two slow tools use up the time of the whole
answer, and the conversation fails again.

**Independent Test**: Give an agent two tools that don't answer and ask one question that needs
both.

**Acceptance Scenarios**:

1. **Given** a tool that doesn't answer, **When** 10 seconds have passed, **Then** the call is
   given up and the agent answers.
2. **Given** two tools that don't answer, **When** the agent calls both in one answer, **Then**
   all calls together take at most 15 seconds, 5 seconds stay free for the answer, and it comes
   within the time limit of the whole answer.
3. **Given** no time for tools is left in this answer, **When** the agent calls another tool,
   **Then** the call isn't made and the agent is told that there is no result.
4. **Given** a voice call, **When** the caller waits for a slow tool, **Then** the short
   remarks of today continue.

---

### User Story 3 - Nothing is done twice (Priority: P1)

As an operator, I want a tool that changes something never to run twice by accident, so that
one request can't cause two changes.

**Why this priority**: Such tools come with #170. The rule that protects them must not get lost
when failed reads become repeatable.

**Independent Test**: Let a tool that is marked as changing something time out and let the
agent call it again.

**Acceptance Scenarios**:

1. **Given** a tool that changes something, **When** its call times out, **Then** the agent is
   told that it isn't clear whether it worked, and the conversation goes on.
2. **Given** this unknown outcome, **When** the agent calls the tool again in the same
   conversation, **Then** no second call is made.
3. **Given** this unknown outcome, **When** the agent calls any other tool in the same
   conversation, **Then** that call isn't made either. The agent says so and helps without tools.

### Edge Cases

- The caller interrupts while a tool runs: the answer of this request is dropped as today. A
  tool that only reads works again in the next answer.
- The time limit of the whole answer is reached while a tool runs: the work ends as today.
- The session ends or is stopped while a tool runs: the work ends as today.
- The result arrives but can't be used, for example because it is too large: it counts as a
  failed call.
- The agent makes two calls at once: only the first is made, as today. The agent is told that
  the second gave no answer, and it can make that call next.
- A tool keeps failing until the steps of the answer are nearly used up: the agent gets no more
  tools and uses the last step to answer.
- The failed attempt can't be closed, for example because the store is unreachable: the
  conversation goes on, and later calls of this conversation may still be refused.

## Requirements

### Functional Requirements

- **FR-001**: A tool call that times out, returns an error or an unusable result, can't reach
  the tool, is refused or has unusable inputs MUST NOT end the answer or the conversation. This
  applies to every kind of tool, by voice and by text.
- **FR-002**: The agent MUST get a fixed text that the tool gave no answer, that it should say so
  in a natural way, go on with everything else and can offer to try again. For a refused call
  the text MUST say only that the call isn't allowed, never why or by which rule. No text may
  contain words from the tool or from the error.
- **FR-003**: A failed call of a tool that only reads MUST be closed as "no answer". Unless
  FR-005 blocks them, the same tool and other tools MUST be callable again in the same
  conversation.
- **FR-004**: Within one answer, the same call (the same tool with the same inputs) MUST NOT be
  made again after it has failed twice. The agent MUST then be told that there is no result.
- **FR-005**: While the outcome of a tool that changes something is unknown, no tool may be
  called in this conversation. The agent MUST be told that it isn't clear whether it worked.
- **FR-006**: One call MUST take at most 10 seconds and all calls of one answer together at most
  15 seconds. Calls MUST end at least 5 seconds before the time limit of the whole answer, even
  if they then get less time.
- **FR-007**: The remarks while the caller waits MUST continue as today.
- **FR-008**: The trace in Test Lab, the records and the log MUST show a failed call as today.
- **FR-009**: The time limit of the whole answer, a stop, an interruption and the end of the
  session MUST still end the work as today.
- **FR-010**: The documentation MUST describe the new rule and the time limits.
- **FR-011**: A failed tool MUST NOT count as a request that no model answered (#757).

## Success Criteria

### Measurable Outcomes

- **SC-001**: In automated tests by voice and by text, all three failures (time limit, error,
  unreachable) lead to an answer, and the next question with the same tool works. They fail
  before the change.
- **SC-002**: With two tools that don't answer, the answer comes within the time limit of the
  whole answer, waiting for tools takes at most 15 seconds, and it ends at least 5 seconds
  before that time limit.
- **SC-003**: A tool that changes something and times out is called exactly once.
- **SC-004**: The change adds at most 250 lines of product code.

## Assumptions

- The 15 seconds count only the time spent waiting for tools, not the time in which the agent
  thinks.
- A text answer has 20 seconds in total, so its tools stop at the latest after second 15. A
  voice answer has 30 seconds, so its tools usually get the full 15.
- Tools that change something are still refused until #170. Their rule is shown with a test
  tool, and this feature doesn't allow them.
- The limits of 10 and 15 seconds are fixed in the code. The issue doesn't ask for a setting.
- The plan fixes the exact texts for the agent.
- Two existing tests change on purpose, as the issue says: the one that expects every other
  problem to end the turn, and the one about failed work and the renewed idle time. Because of
  Q2, others that expect an error after a failed call change too; the plan names each.

## Out of scope

- Allowing tools that change something (#170).
- Several tool calls at the same time. Agents call one tool after the other, as today.
- The time limits of the whole answer.
- What happens when no model answers (#757). Either change can be merged first.
