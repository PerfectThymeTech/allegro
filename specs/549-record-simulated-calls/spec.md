# Feature Specification: Console v2 · Record and play the voice calls of simulated callers

**Feature Branch**: `copilot/feature-console-v2-record-play-voice-calls`

**Issue**: #549

**Created**: 2026-12-29

**Status**: Draft

**Input**: [Console v2 · Record and play the voice calls of simulated callers](https://github.com/PerfectThymeTech/allegro/issues/549): whoever starts a voice call of a simulated caller, or a Quality run with such calls, can choose to record them and play each call next to its result.

**Observed today**: the calls of simulated callers are never recorded. The page of a call says "Only the transcript is kept.", and the runtime refuses a simulated call that asks for a recording. Someone who sees a bad result can only read it.

**Expected**: a call whose starter chose **Record the calls** can be played next to its transcript and its scores. Every other call stays without a recording, as today.

```sdd-scope
{
  "repair": false,
  "expected": "A person who starts a voice call of a simulated caller or a Quality run with such calls can choose to record them, testers and editors can play each recorded call next to its result, and the starter can delete the recordings of the run",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get a new choice before a call or run, and testers and editors get a player in its result"},
    "intentChanged": {"value": "yes", "fact": "Spec 363 decided in its Q2 that the sound of simulated calls is never recorded; this feature records it when the starter chooses it"},
    "interaction": {"value": "yes", "fact": "A choice before the start, a player, one sentence for a missing recording, and a question before deleting"},
    "interface": {"value": "yes", "fact": "The runtime refuses a signed permit of a simulated call that asks for a recording and has to accept it on the side that answers the call"},
    "data": {"value": "yes", "fact": "A stored call keeps whether a recording was chosen and which recording belongs to it, and the recordings store gets the sound of simulated calls"},
    "access": {"value": "yes", "fact": "The existing rules for recordings of runs get their first use, so testers and editors can hear simulated calls that nobody could play before"},
    "security": {"value": "yes", "fact": "A refusal in the runtime is narrowed, and the signed permit has to name the person who started the call as the owner of the recording"},
    "privacy": {"value": "yes", "fact": "The generated voices of a call and what the agent says are kept for up to 30 days instead of not at all"},
    "breaking": {"value": "no", "fact": "Stored calls and runs stay readable, and calls without the choice run as before"},
    "destructive": {"value": "yes", "fact": "The starter can delete all recordings of a run"},
    "irreversible": {"value": "yes", "fact": "A deleted recording can't be restored, because the store keeps no copies"}
  }
}
```

Acceptance scenarios: new cases for choosing, playing, missing recordings, access and deleting, listed under the user stories below.

Visual decision: the pages keep their structure and reading order. The choice **Record the calls**, with one sentence about it, stands directly before the button that starts the call or run. In a result, the player or the one sentence about the recording stands between the outcome and the transcript, so that a reader sees the outcome, then listens, then reads. **Delete recordings** stands once per call or run, not at each player.

Diagram decision: required

## User Scenarios & Testing *(mandatory)*

"Starter" is the person who started the call or the run. Only editors can start them, as today. "Tester" and "editor" are the existing roles.

### User Story 1 - Listen to the calls of a Quality run (Priority: P1)

An editor starts a run on Quality, chooses to record its calls, and listens to the ones that failed.

**Why this priority**: a run has the most calls, and a failed call is the reason to listen.

**Independent Test**: start a run with two voice callers and the choice on, open each result and play it.

**Acceptance Scenarios**:

1. **Given** recording is on and the run has at least one voice caller, **When** an editor opens the question before the start, **Then** it offers **Record the calls**, switched off, and says that the recordings are deleted after 30 days.
2. **Given** the choice is on, **When** a call of the run has ended and its result is opened, **Then** the editor can play it, pause it and jump, and hears both voices.
3. **Given** the choice is off, **When** the run ends, **Then** no sound was stored and the result of each call says that it wasn't recorded.
4. **Given** a run without voice callers, **When** the editor starts it, **Then** the choice isn't offered.
5. **Given** the editor recorded the last run, **When** they start another one, **Then** the choice is off again.

---

### User Story 2 - Listen to one call (Priority: P2)

An editor tries one voice caller on the Simulated callers page and listens to the call afterwards.

**Why this priority**: it is the quickest way to check one caller, and uses the same parts as story 1.

**Independent Test**: start one call with the choice on, wait for its end and play it.

**Acceptance Scenarios**:

1. **Given** recording is on and a voice caller is selected, **When** an editor looks at the button that starts the call, **Then** **Record the calls** is offered, switched off, with the same sentence.
2. **Given** the choice is on, **When** the call has ended, **Then** its recording plays above the transcript.
3. **Given** a caller for text, **When** an editor looks at the same place, **Then** the choice isn't offered.
4. **Given** a call of this caller is already going on, **When** another editor starts it with the choice on, **Then** they see the call that is going on, and its starter's choice stays.

---

### User Story 3 - Know why there is nothing to play (Priority: P2)

A tester opens a result and sees in one sentence why a call can't be played, or that a part is missing.

**Why this priority**: without it, a missing player looks like a fault of the page.

**Independent Test**: open results whose recording was refused, is incomplete, has expired or was deleted.

**Acceptance Scenarios**:

1. **Given** the call wasn't recorded because nobody chose it or no recording was free, **When** the result is opened, **Then** it says that the call wasn't recorded.
2. **Given** a recording that is incomplete, **When** the result is opened, **Then** the stored part plays and the result says that it is incomplete.
3. **Given** a recording that expired, was deleted or couldn't be stored, **When** the result is opened, **Then** one sentence says that it can no longer be played.
4. **Given** recordings can't be reached right now, **When** the result is opened, **Then** the page says so and offers **Try again**, and the transcript and the scores stay readable.
5. **Given** any of these cases, **When** the scores are read, **Then** they are the same as without a recording.

---

### User Story 4 - Delete the recordings (Priority: P3)

The starter deletes the recordings of a call or a run that they no longer need.

**Why this priority**: recordings expire on their own after 30 days, so deleting can come last.

**Independent Test**: delete the recordings of a finished run as its starter, and look at the same run as another person.

**Acceptance Scenarios**:

1. **Given** a finished run with recordings, **When** its starter chooses **Delete recordings** and confirms the question, **Then** all its recordings are gone and its results stay.
2. **Given** another tester or editor, **When** they open the same run, **Then** they can play the calls but aren't offered **Delete recordings**, and the server refuses them too.
3. **Given** the run is still going on, **When** its starter opens it, **Then** deleting isn't offered yet.
4. **Given** deleting stops halfway, **When** the starter tries again, **Then** it goes on and the page never says "deleted" before all recordings are gone.

### Edge Cases

- Recording is switched off or can't be reached between opening the page and starting: the call takes place without a recording, and its result says so.
- The runtime is older than the console and still refuses recordings of simulated calls: the choice isn't offered, so that no call fails because of it.
- All places for recordings are taken: the call takes place and its result says that it wasn't recorded.
- A run is cancelled during a call: what was recorded until then plays as incomplete or complete, like in Test Lab.
- Recording is switched off later: existing recordings still play until they expire, as in Test Lab.
- Calls from before this feature have no recording and say that they weren't recorded.
- A result is opened right after the call: the page waits for the recording, as in Test Lab.
- Two players on one page: starting one stops the other.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Choice**: Before a call of a voice caller, and before a Quality run with at least one voice caller, the editor can choose **Record the calls**. It is off each time, is never saved for a caller or person, and says that the recordings are deleted after 30 days.
- **FR-002 When it's offered**: The choice is offered only if the environment records, recording can be reached and the runtime can record simulated calls. Otherwise the pages work as today.
- **FR-003 What is recorded**: With the choice on, each voice call of the call or run is recorded with both voices, once. Without it, and for text, nothing is recorded. The runtime accepts it only for a call whose signed permit asks for it. [NEEDS CLARIFICATION: Q1, may this replace the rule that simulated calls are never recorded?]
- **FR-004 Playing**: The result of a recorded call has the player of Test Lab, with play, pause and jump. There is no second player.
- **FR-005 Missing recordings**: The result of a voice call without a playable recording says so in one sentence, as in story 3. Expired, deleted and never stored recordings share one sentence, because the server deliberately doesn't tell them apart.
- **FR-006 No effect on the call**: A refused, failed or incomplete recording changes neither the call, its transcript, its scores nor the result of the run.
- **FR-007 Listening**: Testers and editors can play the recordings of calls and runs that they can open. [NEEDS CLARIFICATION: Q2, who can play recordings of a run on a draft?]
- **FR-008 Deleting**: Only the starter can delete, after a question, and always all recordings of the call or run together. It is possible once the call or run has ended. The results stay. The server checks this, not only the page.
- **FR-009 Owner**: The owner of a recording is the person who started the call or run, not the technical name under which the console makes the call.
- **FR-010 Records**: Logs hold identifiers and outcomes, never sound or words. Playing and deleting are recorded for audit as today.
- **FR-011 Documentation**: The documents and the page text that say that simulated calls are never recorded are corrected in the same change.

### Key Entities

- **Call or run**: keeps whether its starter chose to record, and an identifier that its recordings share and that is never used again.
- **Result of a call**: keeps which recording belongs to it, or that there is none.
- **Recording**: the sound of both voices of one call. It belongs to the starter, lasts at most 30 days and is never extended by its call or run.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: From an opened result of a recorded call, a person hears it with one action, without leaving the page.
- **SC-002**: In all tests without the choice, and for all text callers, no recording is stored.
- **SC-003**: In all tested failures of a recording, the call ends as it would without one and its scores are the same.
- **SC-004**: In all tests, a person who isn't the starter can't delete a recording, also when they bypass the page.
- **SC-005**: Each case of story 3 shows exactly one sentence, and it can be read with a screen reader.

## Assumptions

- "A run" in the issue means a run on Quality. **Run all callers** on the Simulated callers page makes no voice calls (decided in [#513](https://github.com/PerfectThymeTech/allegro/issues/513)), so it never offers the choice.
- "As a tester, I start a voice call" means someone who tests. The rights stay as they are: editors start, testers and editors listen.
- A dataset case with recorded audio isn't a call of a simulated caller and is never recorded.
- A run lasts for at least as long as its recordings, so a result never disappears before its recording.
- Merging changes nothing in `int` until its images are updated and deployed. Recording itself is switched on separately (#267).
- The changed boundaries need independent reviews of security and privacy by the constitution. [NEEDS CLARIFICATION: Q3, when do they take place?]

## Out of scope

The conversations list, real callers, telephony, recordings of text, downloads, new settings or Azure resources, another lifetime, access for more people, deleting a single call of a run, and voice calls in **Run all callers**.
