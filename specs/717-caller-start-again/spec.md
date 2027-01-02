# Feature Specification: A test run starts a call once more when the simulated caller breaks first

**Issue**: [#717](https://github.com/PerfectThymeTech/allegro/issues/717)

**Observed behavior**: In run 137 of 2 January in `int`, with 20 voice callers, the call "E2E 01
Quick order question" ended as an error before anyone had said a word. The voice connection of
the simulated caller broke about four seconds after its start, while Allegro was ready. The run
counted the call as an error and didn't repeat it. The log has only `failed` for the caller's
side and `live_connection` for the released slot, but not the cause. Since 30 December, about 3
of 300 calls ended with `failed`, for different reasons.

**Expected behavior**: If the simulated caller's side fails before the first word of the
conversation, the run starts this call once more and judges it normally. A second failure, a
failure after the first word and a failure of Allegro's side count as an error, as today. The
result of the run names the call as started twice, and the log names the cause on the caller's side.

```sdd-scope
{
  "repair": true,
  "expected": "A call of a run whose simulated caller's side fails before the first word is started once more and judged normally, the result of the run names it as started twice, and the log names the fixed cause of the failure on the caller's side.",
  "source": {
    "kind": "spec",
    "revision": "commit:33505b27f9cbfc9d961eb845b408fa767e3eb388",
    "reference": "specs/513-voice-caller-runs/spec.md#FR-009",
    "authority": "Approved and merged spec of issue 513: a call of a run that fails or loses its connection counts as an error."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "People see in the result of a run that a call was started twice."},
    "intentChanged": {"value": "yes", "fact": "FR-009 of issue 513 counts every broken call as an error, and FR-006 of issue 126 repeats no conversation that has started; now one failure of the caller's side before the first word is repeated."},
    "interaction": {"value": "yes", "fact": "The result of a run shows one more statement. Nothing new can be operated."},
    "interface": {"value": "yes", "fact": "The documented log of the caller's side names the cause of a failure."},
    "data": {"value": "yes", "fact": "The stored conversation of a run keeps the additional fact that its call was started twice."},
    "access": {"value": "no", "fact": "Sign-in, roles and permits are untouched."},
    "security": {"value": "no", "fact": "The second start uses the same checks, limits and permits as the first one."},
    "privacy": {"value": "no", "fact": "The log gets only a cause from a fixed list, never any words of a call."},
    "breaking": {"value": "no", "fact": "Runs that are stored already keep their form and their verdict."},
    "destructive": {"value": "no", "fact": "Nothing stored is changed or deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior for new runs."}
  }
}
```

**Feature Branch**: `copilot/fix-call-error-in-handoffs`

**Created**: 2027-01-02

**Status**: Clarified

**Input**: "[Bug]: A test run loses a call when the simulated caller's own connection breaks at the start"

**Changes**: one exception from FR-009 of [`specs/513-voice-caller-runs`](../513-voice-caller-runs/spec.md)
and from "No item is repeated by itself" in FR-006 of
[`specs/126-evaluation-runs`](../126-evaluation-runs/spec.md).

**Keeps**: FR-007 of `specs/513-voice-caller-runs`: once a side has spoken, a call is never
started again.

Acceptance scenarios: a second start before the first word (User Story 1), no second start in any other case (User Story 2), a result that names the second start (User Story 3), and the cause in the log (User Story 4).

Visual decision: one plain line of text in the result of a run, no new page, dialog or control. The reading order stays: the verdict, the numbers with the additional statement, then the judges and the failures. The dialog of a call stays as it is.

Diagram decision: not required

## Clarifications

### Session 2027-01-02

- Q1: Where does the result of a run say that a call was started twice? → A: one line in the result
  names these calls, for example "Started twice: E2E 01 Quick order question". This line is enough:
  the dialog of the call stays as it is. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/718#issuecomment-8298233635); covers FR-007 and SC-003)
- Q2: Does a single try of a simulated caller get the second start too? → A: no, only calls of a run.
  The log names the cause for a single try too. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/718#issuecomment-8298233635); covers FR-011)
- Limits from the same comment: the change stays small, the documented diagram gets no new branch,
  and the first start leaves nothing behind that needs a rule of its own. If the plan needs more than
  about 80 new lines of production code, the agent stops and says why before it asks for approval.

## User Scenarios & Testing

### User Story 1 - A fault of the test doesn't cost a goal (Priority: P1)

As an editor who checks a release, I want a run to start a call once more when only the
simulated caller failed before the conversation began, so that the result doesn't depend on
luck.

**Why this priority**: It is the repair.

**Independent Test**: Break the caller's connection once, before anyone speaks, and let the
second start work.

**Acceptance Scenarios**:

1. **Given** a call of a run that nobody has spoken in, **When** the caller's connection breaks,
   **Then** the run starts this call once more, and its judges score the second call normally.
2. **Given** a call that was started twice and then finished, **When** the run ends, **Then** it
   counts as one conversation in all numbers of the run and not as an error.
3. **Given** a run with more calls, **When** one of them is started again, **Then** no two calls
   overlap and the other calls go on as today.

---

### User Story 2 - Real faults stay visible (Priority: P1)

As an editor who checks a release, I want nothing else to be repeated, so that a fault of
Allegro never disappears behind a second call.

**Why this priority**: Without this limit, the repair could hide the faults that a run looks for.

**Independent Test**: Cause each of the failures below and count the starts.

**Acceptance Scenarios**:

1. **Given** a call that was started twice, **When** the caller's side fails again, **Then** the
   call is an error, and there is no third start.
2. **Given** a call in which Allegro or the caller has begun to speak, **When** the caller's
   connection breaks, **Then** the call is an error without a second start.
3. **Given** a call that nobody has spoken in, **When** Allegro's side fails, **Then** the call
   is an error without a second start.
4. **Given** a call that nobody has spoken in, **When** both sides fail together, **Then** the
   call is an error without a second start.
5. **Given** a run that is being cancelled, **When** the caller's side fails, **Then** there is
   no second start, and the call is cancelled as today.

---

### User Story 3 - The second start is not hidden (Priority: P2)

As an editor who reads a result, I want to see that a call was started twice, so that I can
tell a smooth run from one that needed help.

**Why this priority**: The repair would otherwise hide how often the test itself fails.

**Independent Test**: Read the result of a run with a call that was started twice, and of one without.

**Acceptance Scenarios**:

1. **Given** a call that was started twice and passed, **When** someone reads the result of the
   run, **Then** it says so, although a passed call isn't in the list of failures.
2. **Given** a call that was started twice and is an error, **When** someone reads the result of the
   run, **Then** the same line names it.
3. **Given** a run without a second start, or one stored before this feature, **When** someone
   reads its result, **Then** it looks as it does today.

---

### User Story 4 - The log names the cause (Priority: P2)

As an operator, I want the log to name why the caller's side failed, so that I can find the
reason without guessing.

**Why this priority**: Today the cause of these failures can't be found.

**Independent Test**: Break the caller's connection in different ways and read the log.

**Acceptance Scenarios**:

1. **Given** a caller's side that fails, also after the first word, **When** an operator reads the
   log, **Then** it names one cause from a fixed list and says that it was the caller's side.
2. **Given** such a log entry, **When** it is checked for content, **Then** it has no words of the
   call, no instructions and no text of the voice service.

### Edge Cases

- The second start finds the runtime full: the call waits, as a first start does today. It keeps
  the fact that it has used its second start.
- The app restarts after the first start failed: the call never gets more than two starts.
- Nobody speaks within the time for a start, but no connection breaks: this is no failure of the
  caller's side, and the call is an error as today.
- The empty conversation of the first start and its recording without words need no rule of their own:
  they are treated like those of a start that the runtime refused.
- A call is recorded: the result belongs to the second call and offers only its recording.
- The result of a stopped run shows no numbers today. It then shows no line about the second start
  either.
- The caller's side can't even begin: if the runtime is full or away, the call waits, and if it
  refuses the caller, the call is an error. Both are as today, and neither leads to a second start.

## Requirements

### Functional Requirements

**The second start**

- **FR-001**: If the simulated caller's side of a call in a run fails before the first word, the
  run MUST start this call once more.
- **FR-002**: The first word is the first speech of either side that the test receives, also an
  unfinished word and Allegro's greeting. From then on, a call MUST NOT be started again.
- **FR-003**: There MUST NOT be a second start if Allegro's side has failed, if both sides have
  failed or if it isn't clear which side failed. The same applies to a cancelled run, a stopping
  app and a time limit.
- **FR-004**: A call MUST have at most two starts, also after waiting or a restart of the app. A
  second failure MUST count as an error with the same reasons as today.
- **FR-005**: The second call MUST be new: the same simulated caller and version of Allegro, its
  full time, and nothing from the first start. Only the second call is judged, measured and shown.
- **FR-006**: The first start MUST have ended on both sides before the second one begins, so
  that calls of a run still never overlap and take no more places than today.

**The result**

- **FR-007**: One line in the result of the run MUST name every call that was started twice, for
  example "Started twice: E2E 01 Quick order question", whether the call passed, failed or ended as
  an error. The dialog of a call MUST stay as it is.
- **FR-008**: The second start MUST NOT change the verdict rules, the thresholds or the numbers
  of the run. Stored runs MUST stay readable and keep their verdict.

**The log**

- **FR-009**: When the caller's side fails, the log MUST name the cause from a fixed list, in the
  same way as it does for Allegro's side, and make clear that it was the caller's side.
- **FR-010**: Log entries MUST hold no words of a call, no instructions and no text from the voice
  service.

**Scope**

- **FR-011**: The second start applies only to calls of a run. Single tries of a caller, written
  conversations and the calls of real callers MUST run as they do today. The log names the cause
  (FR-009) for a single try too.
- **FR-012**: The maintained documentation MUST describe the second start, the line in the result
  and the cause in the log. Its diagrams stay as they are.

### Key Entities

- **Call of a run**: As today, with the additional fact that it was started twice. Without this
  fact, it was started once.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In every test in which only the caller's side fails once before the first word, the
  call is judged, and the run has no error because of it.
- **SC-002**: In every test with a second failure, with a failure after the first word or with a
  failure of Allegro's side, the call is an error. It had two starts in the first case and one
  in the others.
- **SC-003**: Every call that was started twice can be recognized in the result, and no other.
- **SC-004**: Every failure of the caller's side in the tests has a cause in the log, and known
  test text of a call appears in no log entry.

## Assumptions

- "The caller's side fails" means every failure of the simulated caller and not only a broken
  connection, because the issue names the side and its connection is the example.
- The greeting counts as the first word. The issue speaks of the first word of the conversation,
  and FR-007 of `specs/513-voice-caller-runs` already forbids a new start once a side has spoken.
- The second start begins as soon as the first one has ended, without a setting for the number
  of starts.
- All calls use the same kind of voice connection. If the log names one more way in which it breaks,
  the entry can therefore appear for other calls too. Nothing else changes for them.
- The cause is in the log and not on the page: the page already shows an error without its cause.
- Out of scope: why the voice connection breaks, the other failures since 30 December, and the
  second attempt at starting a voice ([`specs/696`](../696-voice-start-second-attempt/spec.md)), which stays.
