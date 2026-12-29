# Feature Specification: Console v2 · Quality: calls of voice callers in a run

**Feature Branch**: `copilot/feature-console-v2-voice-caller-calls`

**Issue**: #513

**Created**: 2026-12-28

**Status**: Draft

**Input**: [Console v2 · Quality: calls of voice callers in a run](https://github.com/PerfectThymeTech/allegro/issues/513): a run also makes the calls of voice callers, and their results count for the release gate.

```sdd-scope
{
  "repair": false,
  "expected": "A run on the Quality page also makes one call for each voice caller that is on, one after another, and each result counts for the pass rate and the release gate",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors see calls in the question before the start, in the result and in the dialog of a conversation"},
    "intentChanged": {"value": "yes", "fact": "Runs leave voice callers out today; now they call"},
    "interaction": {"value": "yes", "fact": "The question before the start names calls and minutes, results of calls are marked Voice, and Cancel run ends a call within two seconds"},
    "interface": {"value": "no", "fact": "A run uses the two voice connections that Try one call uses, and the runtime's permit already allows a spoken simulated call that names a draft"},
    "data": {"value": "yes", "fact": "A stored conversation of a run says that it was a call, and its messages keep the times when each side spoke"},
    "access": {"value": "no", "fact": "The roles and the rules for who may read a run stay as they are"},
    "security": {"value": "yes", "fact": "A spoken simulated call can now reach the agents and tools of a draft, not only of the live version"},
    "privacy": {"value": "yes", "fact": "The words of calls are stored with a run, and everyone who may read that run can read them"},
    "breaking": {"value": "no", "fact": "Stored runs and results stay readable, and text conversations run as before"},
    "destructive": {"value": "no", "fact": "Only new results are stored; nothing stored is changed or deleted"},
    "irreversible": {"value": "no", "fact": "Reverting the change leaves voice callers out of runs again"}
  }
}
```

Acceptance scenarios: new cases for calls in a run, their order and places, judging, the mark and times, cancelling, errors, and a run with only voice callers, listed under the user stories below.

Visual decision: the Quality page, the question before the start and the dialog of a conversation keep their structure and reading order. The question gets one sentence about the calls below the total and, only if it applies, one line that names voice callers without a verdict. A result of a call has the small mark "Voice" beside its name, and each part of its transcript shows when it was said.

Diagram decision: required

## Clarifications

### Session 2026-12-28

- Q: Should **Run all callers** on the Simulated callers page also make calls, or only a run on the Quality page? → A: Only the runs of the Quality page make calls. **Run all callers** still leaves voice callers out and says so. (Q1, covers FR-001; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8167717297))
- Q: How many calls may one run make at most? → A: 20. With more voice callers on, the run doesn't start, and the page says how many to switch off. (Q2, covers FR-004; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8167717297))

### Session 2026-12-29

- Q: What should happen when a judge needs the trace, which a call doesn't store? → A: It is "Not applicable", with the reason, and doesn't count for that call. The page also says before the run that a voice caller whose judges all need the trace gets no verdict. (Q3, covers FR-002 and FR-010; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168529728))
- Q: Who reviews the security and privacy of calls in a run, and when? → A: As for #363: an independent review agent reads the finished code before calls in a run go to `int`. @marvinbuss arranges that and records it in #273. The decision for `int` with one person is in #514, option A. (Q4, covers the assumptions; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168529728))
- Q: May the evaluation hold four of the five conversations for a moment during a deployment? → A: Yes, only during a deployment, and the exception is named. (Q5, covers FR-006 and SC-005; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168529728))
- Q: How should **Cancel run** end a call within two seconds when the storage answers slowly? → A: The cancel reaches the call directly inside the app. The stored run stays the way for another instance. (Q7, covers FR-008 and SC-003; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168529728))
- Q: Which voice callers does the notice before the start name? → A: Each one whose call gets no verdict because of the trace: no judge that can block a release can score the call, and at least one of its judges needs the trace. So it also names a caller whose other judges only advise. (Q11, covers FR-002; agent decision Q11)
- Q: What happens if the cancel has ended the call but can't be stored? → A: The page says that cancelling failed, as today. The call counts as an error and isn't repeated, and the run goes on until it is cancelled again. (Q12, covers FR-008 and FR-009; agent decision Q12)
- Q: What should **Cancel run** do when the next call is just starting, or when the cancel can't be stored in time? → A: No call begins after a cancel, and the page never claims more than what is stored. From that moment the app starts no further call of this run and ends one that is still connecting. If the cancel can't be stored within 10 seconds, the page says that it failed, as today, and the run goes on. (Q13, covers FR-008 and FR-009; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168918243))

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Test a draft with calls (Priority: P1)

An editor starts a run and sees whether the draft also passes when customers call.

**Why this priority**: Most customers call, but the release gate only looks at written conversations.

**Independent Test**: With one text caller and two voice callers that are on, start a run with a stand-in for the voice model and read its result.

**Acceptance Scenarios**:

1. **Given** at least one voice caller that is on, **When** an editor starts a run on the Quality page, **Then** the run makes one call for each of them with the draft or live version that was chosen.
2. **Given** two voice callers with limits of 5 and 7 minutes, **When** the question before the start opens, **Then** it says that there are 2 calls and that they take at most 12 minutes.
3. **Given** a run with text conversations and calls, **When** it starts, **Then** all text conversations start before the first call, and the calls follow one after another.
4. **Given** a finished call, **When** its judges have read the transcript, **Then** its result counts for the pass rate and the release gate like that of a text caller.
5. **Given** only voice callers and no text conversation, **When** an editor opens the Quality page, **Then** a run can start.
6. **Given** 23 voice callers that are on, **When** an editor wants to start a run on the Quality page, **Then** it doesn't start, and the page says that a run makes at most 20 calls and that 3 voice callers have to be switched off.
7. **Given** a voice caller that is on, **When** an editor chooses **Run all callers** on the Simulated callers page, **Then** no call is made, and the page says that voice callers are left out.
8. **Given** a voice caller whose judges all need the trace, **When** the question before the start opens, **Then** it names this caller and says that its call gets no verdict and why. The run can still start.

---

### User Story 2 - Read a failed call (Priority: P1)

An editor opens a failed call and reads where it went wrong.

**Why this priority**: A failed gate helps only if the editor sees the reason.

**Independent Test**: Let a judge fail a call, then open it from the result.

**Acceptance Scenarios**:

1. **Given** a result of a call, **When** the list shows it, **Then** it is marked "Voice".
2. **Given** a result of a call, **When** the editor opens it, **Then** the dialog shows what each side said, in the order in which they started to speak, with the times, and the result of each judge. A judge that needs the trace is "Not applicable", with the reason.
3. **Given** a run that was stored before this feature, **When** someone opens it, **Then** it looks as before, without the mark.

---

### User Story 3 - Stop or survive a call (Priority: P1)

A call never holds up a run or its places longer than needed.

**Why this priority**: A call uses two of three places and can take ten minutes.

**Independent Test**: Cancel during a call, and let another call lose its connection in the middle of a run.

**Acceptance Scenarios**:

1. **Given** a call that is going on, **When** an editor chooses **Cancel run**, **Then** the call ends within two seconds, and calls that wait don't start.
2. **Given** a call that is going on and a storage that answers slowly, **When** an editor chooses **Cancel run** in the same instance of the app, **Then** the call still ends within two seconds.
3. **Given** a call that fails or loses its connection, **When** it ends, **Then** it counts as an error, isn't repeated by itself, and the run goes on.
4. **Given** a waiting call and text conversations of the same run, **When** a place becomes free, **Then** no text conversation takes it before the call has its two places.

### Edge Cases

- Someone has a **Try one call** going on: the call of the run waits until it has ended.
- A call of the run is going on: **Try one call** is refused as "in use", as today.
- The runtime is full or away before anyone has spoken: the call waits and is tried again, as a text conversation does. The run stops as today if nothing can start for an hour.
- An instance of the app stops: its call ends as an error, and the run goes on. Calls that hadn't started still run.
- **Cancel run** comes from another instance of the app, which exists only during a deployment: the call still ends within two seconds, unless the storage answers slowly at that moment. Then it ends with the first answer.
- **Cancel run** arrives between two calls, or while the next one is connecting: that call doesn't begin.
- **Cancel run** has ended the call, but the storage fails or takes longer than 10 seconds: the page says that cancelling failed. The call counts as an error, and the run goes on until it is cancelled again.
- Two instances of the app run side by side during a deployment: for a moment, the evaluation can hold four of the five conversations.
- Another version goes live during a run on the live version: the run stops as today, and its call ends.
- A voice caller is changed or switched off after the start: the run uses the version from the start.
- A voice caller has no judge that can score a call: its conversation has no verdict, as for a text caller. If the reason is the trace, the question before the start says so.
- Another person switches a voice caller on while the question is open, so that there are more than 20: the start is refused with the same reason, and nothing is stored.
- An old caller still has both channels: it is left out, and the question says so.
- The live run used for comparison has no calls: failed calls of the draft are "Not compared", as today.

## Requirements *(mandatory)*

### Functional Requirements

**Start**

- **FR-001 Calls in a run**: A run of the Quality page makes one call for each voice caller that is on, the same way as **Try one call**, with the draft or live version that the run tests. There is no extra switch. Old callers with both channels stay left out. **Run all callers** on the Simulated callers page makes no calls: it still leaves voice callers out and says so.
- **FR-002 Question before the start**: It says how many calls there are and how many minutes they take at most, which is the sum of the callers' limits because calls never overlap. The time of the whole run includes them. It also names each voice caller whose call gets no verdict because its judges need the trace. It no longer says that runs can't call.
- **FR-003 Only voice callers**: A run can start with only voice callers. "Nothing to run" appears only if there is neither a text conversation nor a call.
- **FR-004 Length**: A run makes at most 20 calls. With more voice callers on, it doesn't start, and the page says how many of them to switch off. The limit of 200 conversations for a run includes its calls.

**Order and places**

- **FR-005 Order**: The text conversations of a run start first. Its calls follow one after another.
- **FR-006 Places**: A call takes two of the three places of the evaluation and gives both back after every ending. It waits until two are free. No text conversation of the same run takes a place from a waiting call. Each instance of the app counts its own places, so only while two of them run side by side during a deployment can the evaluation hold more, at most four.
- **FR-007 Waiting**: A call that can't begin because the runtime is full or away waits like a text conversation. Once a side has spoken, a call is never started again.

**Endings**

- **FR-008 Cancel**: **Cancel run** ends a call within two seconds, also while it connects, in the middle of a sentence and while the storage answers slowly. From that moment, no further call of the run begins. From another instance of the app it does the same through the stored run, and can take longer only while the storage answers slowly. If the cancel can't be stored within 10 seconds, the page says that it failed, and the run goes on. The page never says that a run is cancelled before that is stored. Text conversations still end after their current turn. The question about cancelling says both.
- **FR-009 Errors**: A call that fails, loses its connection or is interrupted by a stopping instance counts as an error, like any other conversation of a run. The run goes on. So does a call that a cancel has ended, if the cancel couldn't be stored: it counts as an error, gives its places back and isn't repeated.

**Results**

- **FR-010 Judges**: The judges of the caller that are set for voice or for both channels read the transcript of a finished call. They don't hear it. A judge that needs the trace, which a call doesn't store, is "Not applicable" with the reason and doesn't count for that call. The rules for blocking a release, thresholds and errors stay the same.
- **FR-011 Mark and times**: Results of calls are marked "Voice", in words and not only by an icon or color. The dialog shows each part with its time.
- **FR-012 Stored runs**: Runs and results from before this feature stay readable and keep their verdict.

**Operation**

- **FR-013 What is kept**: Only the transcript and its times are kept, never sound. They expire with the run.
- **FR-014 No content in logs**: Logs, traces and audit records hold no words of a call and no instructions.
- **FR-015 Availability**: Calls in a run exist only in v2 and only with the evaluation setting.
- **FR-016 Accessibility**: The changed parts work with the keyboard, in both themes and at 320 px.
- **FR-017 Documentation**: The maintained documentation, with its diagrams of a run, describes calls, their order, places, endings and results, and no longer says that the Quality page leaves voice callers out.

### Key Entities

- **Conversation of a run**: As today, with the additional fact that it was a call. A conversation without that fact was written.
- **Part of a call**: What one speaker said, with the times when it started and stopped, as for **Try one call**.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With N voice callers that are on, up to 20, a finished run of the Quality page has exactly N calls, and no two of them overlap.
- **SC-002**: When only a call misses the threshold of a judge that can block a release, the run fails in every test.
- **SC-003**: **Cancel run** ends a call within two seconds in every test, also with a slow storage. The only exception is a cancel from another instance while the storage is slow.
- **SC-004**: After every ending of a call, both of its places are free again.
- **SC-005**: At every moment of a run, the evaluation holds at most three of the runtime's five conversations, so two stay free for people. The only exception is a deployment: while two instances run side by side, it can hold four for a moment.
- **SC-006**: Every stored run from before this feature opens with the same result.
- **SC-007**: Known test text of a call appears in no log, trace or audit record.

## Assumptions

- Calls follow the rules of #363 wherever this specification says nothing else: voices, interruptions, limits, endings and the words at the edge of an interrupted part.
- The runtime allows one spoken simulated call in the whole app, so calls of a run and **Try one call** exclude each other.
- The caller's last words, after which the call ends, stay without an answer and don't go to the judges, as in a text conversation.
- While only one person uses `int`, with made-up data, an independent review agent reads the finished code for security and privacy before calls in a run go to `int`. @marvinbuss arranges that and records it in #273. The reviews by the owners stay in #273 and must also cover calls with a draft before other people get access.
- #363 has merged.

### Out of scope

- **Listen in** during a run, sound that is kept (#267), voice cases of datasets, more than one call at the same time, response times (#374) and turn-taking (#155).
