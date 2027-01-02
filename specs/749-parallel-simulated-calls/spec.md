# Feature Specification: A test run holds two simulated calls at the same time

**Issue**: [#749](https://github.com/PerfectThymeTech/allegro/issues/749)

**Observed behavior**: A test run holds one simulated call after the other, so 20 calls take more
than half an hour. The console never brings about more than two conversations at the same time.
Therefore nobody can test the limit of five conversations in `int`, and the log doesn't say how busy
the runtime is.

**Expected behavior**: Whoever starts a run with voice calls can choose one or two calls at the same
time. Two calls stay completely separate. While conversations run, the log says every 30 seconds
how many there are and how busy the runtime is. The result of a run says how many calls it held at
the same time.

```sdd-scope
{
  "repair": false,
  "expected": "A run with voice calls can hold one or two simulated calls at the same time without mixing anything between them, its result names that number, and the runtime logs its load every 30 seconds while at least one conversation runs.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get a new choice when they start a run, and the result shows one more statement."},
    "intentChanged": {"value": "yes", "fact": "Calls of a run never overlap today; with the new choice two of them do."},
    "interaction": {"value": "yes", "fact": "The dialog that starts a run gets the choice Calls at the same time."},
    "interface": {"value": "yes", "fact": "The runtime accepts more technical identities from the console and writes a new documented log line."},
    "data": {"value": "yes", "fact": "A stored run keeps how many calls it holds at the same time."},
    "access": {"value": "yes", "fact": "The runtime accepts additional technical identities for simulated calls. Roles of people are untouched."},
    "security": {"value": "yes", "fact": "The additional identities pass the same signed permits and checks, and the separation of two calls depends on them."},
    "privacy": {"value": "no", "fact": "The log line holds only four numbers, never content or identities."},
    "breaking": {"value": "no", "fact": "Stored runs keep their form and verdict, and one call at a time stays the default and works as today."},
    "destructive": {"value": "no", "fact": "Nothing stored is changed or deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores one call at a time for new runs."}
  }
}
```

**Feature Branch**: `copilot/add-several-simulated-calls`

**Created**: 2027-01-02

**Status**: Draft

**Input**: "[Feature]: Console v2 · Several simulated calls at the same time"

**Changes**: the rule that calls of a run never overlap, in
[`specs/513-voice-caller-runs`](../513-voice-caller-runs/spec.md) and FR-006 of
[`specs/717-caller-start-again`](../717-caller-start-again/spec.md). It now applies only to runs with
one call at a time. The two starts of the same call still never overlap.

Acceptance scenarios: a faster run (User Story 1), two calls that stay separate (User Story 2), the load in the log (User Story 3), and a result that names the number (User Story 4).

Visual decision: one small choice **Calls at the same time** with the values 1 and 2 in the existing dialog, above **Record the calls**, and a few words in the existing result. No new page. The dialog reads: how many conversations and calls, how long they take with the chosen number, what is left out, then the choices, then the buttons.

Diagram decision: not required

## User Scenarios & Testing

### User Story 1 - A run is faster (Priority: P1)

As an editor, I want a run to hold two calls at the same time, so that I get the result in about
half the time.

**Why this priority**: It is the reason for the feature, and the load test of #732 needs it.

**Independent Test**: Start the same run of voice callers with 1 and with 2, and compare how long the
calls take and how many run at the same time.

**Acceptance Scenarios**:

1. **Given** the dialog that starts a run with voice calls, **When** it opens, **Then** it offers
   **Calls at the same time** with 1 and 2, and 1 is chosen.
2. **Given** the dialog, **When** the editor chooses 2, **Then** the time that it names fits two calls
   at the same time.
3. **Given** a run with 2, **When** its text conversations have begun and enough places are free,
   **Then** two calls run at the same time, and the next call starts when one of them ends.
4. **Given** a run with 1, **When** it runs, **Then** it behaves exactly as today.
5. **Given** two calls that run, **When** a person starts a test conversation, **Then** one of the
   five places is free for it.
6. **Given** a run without voice calls, **When** the dialog opens, **Then** it has no such choice.

---

### User Story 2 - Two calls stay separate (Priority: P1)

As an editor who checks a release, I want each call to keep its own sound, words and result, so that
I can trust the verdict.

**Why this priority**: A mixed result would be worse than a slow one.

**Independent Test**: Hold two calls with different words, sound and endings, and check everything that
is stored and judged for each one.

**Acceptance Scenarios**:

1. **Given** two calls at the same time, **When** both have ended, **Then** the transcript, the times,
   the recording and the scores of each one come only from that call.
2. **Given** two calls at the same time, **When** one of them fails or ends, **Then** the other one goes on.
3. **Given** the runtime has no place for a call, **When** it wants to start, **Then** it waits and is
   tried again, while the other call goes on.
4. **Given** two calls at the same time, **When** the run is cancelled, **Then** both end as quickly as
   one call does today, and no other call starts.
5. **Given** two calls at the same time, **When** the app restarts, **Then** each of them counts as an
   error as today, and the run goes on with the calls that wait.

---

### User Story 3 - The log shows the load (Priority: P1)

As a maintainer, I want to see in the log how many conversations ran and how busy the runtime was, so
that I can judge the present setup under load.

**Why this priority**: Without it, the test under load has no result.

**Independent Test**: Hold conversations for a few minutes, end them, and read the log.

**Acceptance Scenarios**:

1. **Given** at least one conversation runs, **When** 30 seconds have passed, **Then** the log has one
   line with the number of conversations, the processor time in percent, the memory, and how late the
   event loop was at most since the line before.
2. **Given** no conversation runs, **When** time passes, **Then** there is no such line.
3. **Given** such a line, **When** it is checked, **Then** it holds no content and no identity.

---

### User Story 4 - The result names the number (Priority: P2)

As an editor who reads a result, I want to see how many calls ran at the same time, so that I don't
compare the times of two runs that were made differently.

**Why this priority**: More load can make answers slower without any change of the tested version.

**Independent Test**: Read the results of one run with 1, one with 2 and one from before this feature.

**Acceptance Scenarios**:

1. **Given** a finished run with voice calls, **When** someone reads its result on **Quality**, **Then**
   it says how many calls ran at the same time. [NEEDS CLARIFICATION: the chosen number, or the most
   that really overlapped]
2. **Given** two runs with different numbers, **When** **Quality** shows one beside the other, **Then**
   nobody takes the difference of their times for a change of the tested version. [NEEDS
   CLARIFICATION: what the page does with its own comparison]
3. **Given** a run from before this feature, **When** someone reads its result, **Then** it counts as
   one call at a time.

### Edge Cases

- Only one more place is free: the second call waits. It never keeps a place that it can't use.
- The run has only one call, or only one is left: it runs alone.
- Two calls end at the same moment: each is stored and judged once, and no call starts twice.
- A call gets its second start ([`specs/717`](../717-caller-start-again/spec.md)) while the other one
  runs: its first start has ended before, and the other call doesn't notice.
- An editor tries a single caller while two calls run: the try can be refused, as the dialog already
  says. The free place is for a person.
- All five places are taken: judges wait and ask again, as today.
- For a moment during a deployment, two instances of the console run: the runtime still never
  holds more than five conversations.
- A conversation is shorter than 30 seconds: it can end without a line in the log.

## Requirements

### Functional Requirements

**The run**

- **FR-001**: The dialog that starts a run with voice calls MUST offer **Calls at the same time** with
  1 and 2. It MUST be 1 each time the dialog opens, and count for this run only.
- **FR-002**: The run MUST NOT hold more calls at the same time than chosen, and MUST hold that many
  as long as enough calls wait and enough places are free.
- **FR-003**: The dialog MUST name the longest time that the calls should take with the chosen number.
- **FR-004**: The highest number that can be chosen MUST be one value in one place, so that it can grow
  with the limit of the runtime. The server MUST refuse any other number.
- **FR-005**: The run's own conversations MUST take at most four of the five places.
- **FR-006**: If a call finds no place, it MUST wait and be tried again as today, without stopping the
  other call.
- **FR-007**: Cancelling, a restart of the app, a second start and every failure MUST have the same
  effect on each call as today, and no effect on the other call, except that a cancel ends both.

**Separate calls**

- **FR-008**: Calls that run at the same time MUST use different technical identities, on the caller's
  side and on Allegro's side.
- **FR-009**: The runtime MUST accept only a fixed list of these identities, with the same signed
  permits and checks as today. None of them may reach a conversation of a person.
- **FR-010**: Sound, words, times, recording, ending, judges and scores MUST always belong to the call
  that they come from.
- **FR-011**: Runs with one call at a time MUST also work while the console and the runtime have
  different versions, before, during and after an update.

**The log**

- **FR-012**: While at least one conversation runs, the runtime MUST write one line every 30 seconds
  with the number of conversations [NEEDS CLARIFICATION: whether both sides of a simulated call
  count], its processor time in percent, its memory, and the greatest delay of its event loop since
  the line before. Without a conversation, it MUST NOT write this line.
- **FR-013**: The line MUST hold no content and no identities. Writing it MUST NOT hold up or end a
  conversation.

**The result**

- **FR-014**: The result of a run with voice calls on **Quality** MUST say how many calls ran at the
  same time. Stored runs MUST stay readable and count as one call at a time.
- **FR-015**: Verdict rules and thresholds MUST stay as they are.

**Scope**

- **FR-016**: Text conversations, single tries and real callers MUST behave as today. The limit of the
  runtime MUST stay at five.
- **FR-017**: The maintained documentation MUST describe the choice, the log line, how to read it, and
  the comparison in `int`. Diagrams that say one call at a time MUST be corrected.

### Key Entities

- **Run**: As today, with the number of calls that it holds at the same time. Without this number, it is one.
- **Load line**: Number of conversations, processor time in percent, memory, and the greatest delay of
  the event loop in the last 30 seconds. It belongs to no conversation.

## Success Criteria

### Measurable Outcomes

- **SC-001**: With the same 20 callers in `int`, the calls of a run with 2 take at most 60 % of the time
  that they take with 1, if no other tests take places.
- **SC-002**: In every test with two calls, nothing stored, judged or recorded for one call comes from
  the other one.
- **SC-003**: In every test of a cancel, a restart, a full runtime and a broken call, each call has the
  same result as it has today with one call.
- **SC-004**: While conversations run, the log has one load line for every 30 seconds. It has none in a
  time without conversations, and known test text and identities appear in none.
- **SC-005**: For each run with voice calls, its result alone tells how many calls ran at the same time.
- **SC-006**: The maintainer can compare the times to an answer and the load of both runs in `int`
  without any other tool than the page and the log.

## Assumptions

- The issue says that text runs have two conversations at the same time. Today there are up to three.
  Text runs are out of scope, so they keep three.
- As today, calls start only after all text conversations of the run have begun.
- Only runs from **Quality** make voice calls, so only their dialog gets the choice.
- The processor time and the memory belong to the runtime app alone, not to the console.
- The comparison in `int` happens after the merge. It is a check by the maintainer and doesn't
  block the pull request.
- Out of scope: more than two calls, a higher limit of the runtime, and alerts or charts for the load.
- The change stays small: about 300 new lines of product code.
