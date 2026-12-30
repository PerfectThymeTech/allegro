# Feature Specification: In a voice call, waits sound natural and stay short

**Issue**: [#582](https://github.com/PerfectThymeTech/allegro/issues/582)

**Observed behavior**: While a request is worked on, a caller hears what goes on inside
the system. In 20 simulated calls in `int` there were internal steps and team names
("I've passed your question about the delay to the deliveries team"), the same question
twice in a row, and two announcements in one breath in nearly every turn. After the
announcement, nothing more came for up to 10 seconds. In 74 requests there was no
further remark, although 23 answers took longer than 6 seconds.

**Expected behavior**: The caller hears no internal steps, no team names and no question
twice. Before a quick answer there is at most one short acknowledgement. In a longer
wait, short remarks with changing words come, the first ones soon and later ones at
growing distances. Text conversations and the console show progress as today.

**Cause**, confirmed in the code:

- The platform rules of both modalities tell every agent to report progress before each
  tool and with each question. In voice, each report is spoken at once. A question is
  then heard twice: as a report and as the answer.
- Each report is an extra step of the agent before its answer.
- The voice's own first words count as the first remark, and the next remark comes only
  10 seconds after them.

```sdd-scope
{
  "repair": true,
  "expected": "In a voice call the caller hears no internal steps, no team names and no question twice. Before a quick answer there is at most one short acknowledgement, and in a longer wait short, varied remarks follow, the first ones soon and later ones at growing distances. Text conversations and the console keep showing progress.",
  "source": {
    "kind": "contract",
    "revision": "6e9c1771d842b0a99df8e1d9be18dd99bc6af919",
    "reference": "specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027",
    "authority": "The implemented contract of feature 007 details FR-026, which requires quiet handovers: the user is not told that the agent changed. The reports of progress that are spoken today break it."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers hear fewer and other words while they wait, at other times."},
    "intentChanged": {"value": "yes", "fact": "Features 006 and 008 and issue 542 require spoken progress reports of the agents and 10 seconds between remarks. The issue replaces both for voice."},
    "interaction": {"value": "yes", "fact": "The status lines of a voice test in the console get their words from the application instead of an agent. No control or layout changes."},
    "interface": {"value": "no", "fact": "The messages, fields, states and settings of a voice session stay the same. Only the origin of the text in a progress message changes."},
    "data": {"value": "no", "fact": "No stored field or format changes. Stored platform rules of existing versions are not rewritten."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "Permits, connections and checks stay the same, and voice agents get one tool fewer."},
    "privacy": {"value": "no", "fact": "The remarks and status lines are fixed texts without words of a call, and no further content is kept or logged."},
    "breaking": {"value": "no", "fact": "Existing versions and settings keep working."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-internal-announcements-bug` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "Callers hear internal steps and double questions, and then nothing while they wait"

**Restores**: FR-026 of
[specs/007-shared-conversation-history](../007-shared-conversation-history/spec.md).

**Changes for voice calls only**:

- FR-018 to FR-021, FR-040 and SC-004 of
  [specs/006-modality-aware-agents](../006-modality-aware-agents/spec.md): agents no
  longer report progress in voice, and the application writes the status lines.
- The times in FR-024 and SC-004 of
  [specs/008-allegro-platform-hardening](../008-allegro-platform-hardening/spec.md).
  FR-025 of 008 (language, changing words, no invented results) stays.
- The 10 seconds in FR-009 of
  [specs/542-answer-ends-wait](../542-answer-ends-wait/spec.md), and that words after a
  remark don't move the next one. Its rules about the order of remarks and answer stay.

Acceptance scenarios: User Story 1 has the words that are no longer heard, User Story 2 the times of the remarks, and User Story 3 the text conversations and the console.

Diagram decision: not required

Visual decision: No mockup and no new diagram. The console keeps its "Status:" rows between the captions, in the order in which things happen. Only their words change in a voice test. The existing diagram of the waits in the documentation is updated.

## Clarifications

### Session 2026-12-30

The answers Q1 to Q4 are from
[this comment](https://github.com/PerfectThymeTech/allegro/pull/590#issuecomment-8206854932)
by @marvinbuss, to the [published questions](questions.md).

- Q1: How long may the pauses between later remarks get? → A: 5, 6, 7, then 8 seconds
  after the first remark. The limit of 4 seconds applies only until the first remark. An
  answer never waits for a remark that hasn't started yet.
- Q2: What should the status lines in the console say during a voice test? → A: The agent
  and the tool, only in the console. They stay in the existing progress message. Issue
  #585 adds its own message for the start and the end of a request, so this issue doesn't
  add a second one.
- Q3: What should happen in versions whose stored voice platform rules still ask agents to
  report progress? → A: The change applies to them too. The application adds one fixed
  sentence that says so, and the stored text isn't changed.
- Q4: Should the setting "Announce agent changes" still work in voice calls when an editor
  has switched it on? → A: Yes. Without it, no team name is heard.
- Limit from the same comment: issue #583 rewrites the other default voice texts. This
  issue changes only the progress rules in them.
- Q: When has a remark "started", so that an answer waits for it? → A: Once the voice has
  been told to say it. A remark that is only planned is dropped as soon as the answer is
  ready. One that was already sent keeps the limits of issue 542, at most 2 seconds without
  a word: the voice loses an answer that arrives while it starts a remark (agent decision Q5).
- Q: From when does a pause count? → A: From the voice's last word, whoever caused it. If a
  remark stays unspoken, from when it was sent (agent decision Q6).
- Q: How many status lines may one request have? → A: At most 6, as many as an agent could
  report until now, because a test ends when the console has too many rows (agent decision Q7).

## User Scenarios & Testing

### User Story 1 - The caller hears only what is meant for them (Priority: P1)

As a caller, I want a natural conversation without hearing how the system works inside.

**Why this priority**: It happens in nearly every turn and confuses callers.

**Independent Test**: Let agents use tools, hand over and ask a question in a voice
call, and check every text that the voice model is given to say.

**Acceptance Scenarios**:

1. **Given** a voice call, **When** an agent uses a tool or hands over, **Then** the
   voice model gets nothing to say about that step or a team.
2. **Given** a voice call, **When** an agent needs something from the caller, **Then**
   the question is sent to the voice model once, as the answer.
3. **Given** a voice call, **When** an agent works on a request, **Then** it takes no
   extra step to report progress.
4. **Given** a voice call, **When** the work fails, **Then** the caller hears the fixed
   sentence for a failure once, as today.

---

### User Story 2 - A long wait isn't silent (Priority: P1)

As a caller, I want to notice during a longer wait that somebody is still there.

**Why this priority**: Silence makes callers ask again or hang up.

**Independent Test**: Let an answer take 3, 7, 15 and 28 seconds, with and without
words of the voice model itself, and check when the remarks come.

**Acceptance Scenarios**:

1. **Given** a request after which the voice says nothing itself, **When** 2.5 seconds
   have passed without an answer, **Then** the first remark comes.
2. **Given** a request after which the voice says something itself, **When** 4 seconds
   have passed since its last word without an answer, **Then** the next remark comes.
3. **Given** an answer that comes before the times in scenarios 1 and 2, **When** it is
   spoken, **Then** the caller has heard at most one short acknowledgement before it.
4. **Given** a wait that goes on, **When** further remarks come, **Then** the pauses
   before them are 5, 6, 7 and then always 8 seconds, and none has the same words as the
   one before.
5. **Given** a due remark, **When** the caller or the voice is speaking, **Then** the
   remark waits, as today.
6. **Given** a remark that is planned but not sent, **When** the answer is ready, **Then**
   the answer doesn't wait for it and the remark never comes.

---

### User Story 3 - Progress stays visible in text and in the console (Priority: P2)

As an editor who tests a version, I want to see what is being worked on.

**Why this priority**: Editors need it to find problems, but no caller depends on it.

**Independent Test**: Run the same request as a text test and as a voice test and read
the status lines.

**Acceptance Scenarios**:

1. **Given** a text conversation, **When** an agent works on a request, **Then** its
   progress reports appear and stay in the history as today.
2. **Given** a voice test in the console, **When** an agent or a tool is working,
   **Then** the console shows a status line with the names of the agent and the tool, such
   as "Billing Desk is working on it" or "Billing Desk is using get_invoice", and the voice
   doesn't say it.

### Edge Cases

- A version has its own stored voice texts, which still ask for progress reports: its
  voice agents can't report either, and a fixed sentence tells them so. Without the
  sentence, an agent could try to report, and the request would fail.
- An editor has switched on the announcement of agent changes: the new agent still says
  who is helping, also in voice calls.
- Two requests of the same caller are open: a remark for one also counts for the other,
  as today.
- The answer is ready while a remark is being spoken: the answer waits for its end within
  the existing limits, as required by issue 542.
- The voice says something of its own between two remarks: the pause starts again after
  its last word.
- The same tool runs repeatedly: no line is repeated directly after itself, and a request
  has at most 6 status lines.
- The work reaches its limit of 30 seconds: the remarks end and the fixed sentence for a
  failure follows, as today.

## Requirements

### Functional Requirements

- **FR-001**: In a voice call, agents MUST NOT be able to report progress, in any version,
  and the default voice platform rules MUST NOT ask for it. If another text of the version
  still asks for it, the application MUST add one fixed sentence that says that agents don't
  report progress in voice calls. It MUST NOT change the stored text.
- **FR-002**: In a voice call, the voice model MUST NOT be given words to say about a
  tool, an internal step, a handover or a team. The only exception is the announcement
  that an editor has switched on with "Announce agent changes".
- **FR-003**: A question of an agent to the caller MUST be given to the voice model
  exactly once, unless it is sent again under the rules of issue 542 because nobody
  heard it.
- **FR-004**: The first remark MUST come 2.5 seconds after the request when the voice
  has said nothing itself, and otherwise 4 seconds after the last word that the voice
  said itself.
- **FR-005**: Later remarks MUST come after pauses of 5, 6, 7 and then always 8 seconds
  without a word of the voice. An answer MUST NOT wait for a remark that hasn't been sent
  yet. For one that has been sent, FR-006 of issue 542 stays as it is.
- **FR-006**: Remarks MUST be short, MUST NOT have the same words twice in a row, and
  MUST follow FR-025 of feature 008.
- **FR-007**: In a voice test, the application MUST show status lines in the console
  itself, one when an agent starts to work on a request and one when it uses a tool. They
  MUST be fixed texts with only the names of the agent and the tool, MUST NOT have words of
  the call and MUST NOT be spoken. They MUST use the existing progress message, at most 6
  times per request and never twice in a row with the same text.
- **FR-008**: Text conversations MUST keep the reports, status lines, history entries
  and platform rules of today.
- **FR-009**: The default texts in the runtime and in the management application MUST
  stay equal, and the console MUST show the added sentence from FR-001 where it shows an
  agent's instructions. Default texts other than the progress rules MUST NOT change.
- **FR-010**: The documentation of progress, waits and their diagram MUST describe the
  new behavior.

## Success Criteria

- **SC-001**: In all tests of voice calls with tools, handovers and questions, no text
  for the voice model has an internal step or a team name, and each question is sent once.
- **SC-002**: In the tests with answers after 3, 7, 15 and 28 seconds, every remark comes
  within 0.5 seconds of its planned time when nobody is speaking.
- **SC-003**: The existing tests of progress in text conversations pass without a change
  to what they expect.
- **SC-004**: In a repeat of the 20 simulated calls in `int`, no caller hears an internal
  step, a team name or a question twice, and no answer that takes longer than 6 seconds
  comes without a remark or words of the voice before it.

## Assumptions

- The voice's own short words at the start ("I'll check that") stay. They are the one
  acknowledgement that a caller may hear before a quick answer.
- The voice model decides on the exact words. The tests prove what it gets and when, and
  only SC-004 shows what it says.
- In voice, status lines aren't added to the shared history. The agent's question or
  answer is already there.
- Issue #585 (pull request #591) owns the message for the start and the end of a request,
  and issue #583 (pull request #592) owns the other default voice texts. The three can be
  merged in any order.
- Because prompts and tools change, a check with simulated calls in `int` is recorded
  before the release (constitution, Principle XVIII).

## Non-goals

- New settings, a longer limit for the work, or a background sound.
- Progress in text conversations, and the instructions that editors write for their agents.
- Faster answers beyond the steps for reports that voice agents no longer take.
