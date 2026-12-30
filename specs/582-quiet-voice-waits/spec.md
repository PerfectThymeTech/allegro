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
  [specs/542-answer-ends-wait](../542-answer-ends-wait/spec.md). Its rules about the
  order of remarks and answer stay.

Acceptance scenarios: User Story 1 has the words that are no longer heard, User Story 2 the times of the remarks, and User Story 3 the text conversations and the console.

Diagram decision: No new diagram. The existing diagram of the waits in the documentation is updated.

Visual decision: No mockup. The console keeps its status lines as they look today; only the words of these lines in a voice test change.

## Clarifications

None yet. Round 1 is open in [questions.md](questions.md).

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
4. **Given** a wait that goes on, **When** further remarks come, **Then** their
   distances grow and none has the same words as the one before.
5. **Given** a due remark, **When** the caller or the voice is speaking, **Then** the
   remark waits, as today.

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
   **Then** the console shows a status line, and the voice doesn't say it.

### Edge Cases

- A version has its own stored voice platform rules, which still ask for progress
  reports: open, see Q3.
- An editor has switched on the announcement of agent changes: open, see Q4.
- Two requests of the same caller are open: a remark for one also counts for the other,
  as today.
- The answer is ready while a remark is being spoken: the answer waits for its end within
  the existing limits, as required by issue 542.
- Several tools run at the same time or the same tool runs repeatedly: the status lines
  don't flood the console, and no line is repeated directly after itself.
- The work reaches its limit of 30 seconds: the remarks end and the fixed sentence for a
  failure follows, as today.

## Requirements

### Functional Requirements

- **FR-001**: In a voice call, agents MUST NOT be able to report progress, and the
  default voice platform rules MUST NOT ask for it.
- **FR-002**: In a voice call, the voice model MUST NOT be given words to say about a
  tool, an internal step, a handover or a team.
- **FR-003**: A question of an agent to the caller MUST be given to the voice model
  exactly once, unless it is sent again under the rules of issue 542 because nobody
  heard it.
- **FR-004**: The first remark MUST come 2.5 seconds after the request when the voice
  has said nothing itself, and otherwise 4 seconds after the last word that the voice
  said itself.
- **FR-005**: Later remarks MUST come at growing distances. Q1 decides the distances.
- **FR-006**: Remarks MUST be short, MUST NOT have the same words twice in a row, and
  MUST follow FR-025 of feature 008.
- **FR-007**: In a voice test, the application MUST show status lines in the console
  itself. They MUST be fixed texts without words of the call and MUST NOT be spoken.
  Q2 decides what they say.
- **FR-008**: Text conversations MUST keep the reports, status lines, history entries
  and platform rules of today.
- **FR-009**: The default texts in the runtime and in the management application MUST
  stay equal.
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
- Because prompts and tools change, a check with simulated calls in `int` is recorded
  before the release (constitution, Principle XVIII).

## Non-goals

- New settings, a longer limit for the work, or a background sound.
- Progress in text conversations, and the instructions that editors write for their agents.
- Faster answers beyond the steps for reports that voice agents no longer take.
