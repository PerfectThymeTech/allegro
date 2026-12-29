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

Visual decision: the pages keep their structure and reading order. The choice **Record the calls**, with one sentence about it, stands directly before the button that starts the call or run. In a result, the player or the one sentence about the recording stands between the outcome and the transcript, so that a reader sees the outcome, then listens, then reads. On Quality, the list **Recorded calls** stands below **Failed conversations** and is there only if the shown run has recorded calls. **Delete recordings** stands once per call or run, not at each player: on Quality below that list, on the Simulated callers page below the player.

Diagram decision: required

## Clarifications

### Session 2026-12-29

- Q: May calls of simulated callers be recorded when their starter chooses it, although #363 decided that their sound is never kept? → A: Yes, for one call and for runs on Quality. Only the side that answers the call is recorded, once per call. For calls whose starter chose it, this replaces the answer to Q2 of spec 363. (Q1, covers FR-002, FR-003, FR-009, FR-011; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/550#issuecomment-8182184411))
- Q: Who can play the recordings of a Quality run on a draft, which only its starter can open? → A: The rules stay. Only the starter sees the player; the server would still play it for a tester or editor who knows the ID. The reason stands in FR-007, so that it can be checked again before other people get access. (Q2, covers FR-007; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/550#issuecomment-8182184411))
- Q: May an independent review agent review security and privacy on the finished code, before the feature is deployed to `int`? → A: Yes. @marvinbuss arranges it and records it in #267. The approval of the plan names the deferral. (Q3, covers Assumptions; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/550#issuecomment-8182184411))
- Q: Which recordings can be reached, when the pages show only the last call of a caller and the last run on Quality? → A: Those of the call or run that the page shows, like its transcript. After a newer one has started, an earlier recording can't be played or deleted on a page any more and is deleted after 30 days at the latest. A history of calls or runs would be a new part of the pages. (agent decision Q4)
- Q: How does somebody open a recorded call that no judge failed, when Quality lists only failed conversations? → A: Quality gets one list, **Recorded calls**, below **Failed conversations**. It has every recorded call of the shown run, and each entry opens the same result. (agent decision Q5)
- Q: When can recording "be reached" (FR-002), and does FR-008 forbid deleting a single recording through the API? → A: Recording can be reached if the runtime answers and says that it can record. If the storage fails after that, FR-005 and FR-006 apply, and nothing checks the storage. FR-008 describes the pages; the API may delete a single recording. (covers FR-002, FR-008; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/550#issuecomment-8186586873) and [his comment before it](https://github.com/PerfectThymeTech/allegro/pull/550#issuecomment-8186502522))

## User Scenarios & Testing *(mandatory)*

"Starter" is the person who started the call or the run. Only editors can start them, as today. "Tester" and "editor" are the existing roles.

### User Story 1 - Listen to one call (Priority: P1)

An editor tries one voice caller on the Simulated callers page and listens to the call afterwards.

**Why this priority**: it is the quickest way to hear one caller, and everything that a run needs is built with it.

**Independent Test**: start one call with the choice on, wait for its end and play it.

**Acceptance Scenarios**:

1. **Given** recording is on and a voice caller is selected, **When** an editor looks at the button that starts the call, **Then** **Record the calls** is offered, switched off, with the same sentence.
2. **Given** the choice is on, **When** the call has ended, **Then** its recording plays above the transcript.
3. **Given** a caller for text, **When** an editor looks at the same place, **Then** the choice isn't offered.
4. **Given** a call of this caller is already going on, **When** another editor starts it with the choice on, **Then** they see the call that is going on, and its starter's choice stays.

---

### User Story 2 - Listen to the calls of a Quality run (Priority: P2)

An editor starts a run on Quality, chooses to record its calls, and listens to the ones that failed.

**Why this priority**: a run has the most calls, and a failed call is the reason to listen. It uses the parts of story 1.

**Independent Test**: start a run with two voice callers and the choice on, open each result and play it.

**Acceptance Scenarios**:

1. **Given** recording is on and the run has at least one voice caller, **When** an editor opens the question before the start, **Then** it offers **Record the calls**, switched off, and says that the recordings are deleted after 30 days.
2. **Given** the choice is on, **When** a call of the run has ended and its result is opened, **Then** the editor can play it, pause it and jump, and hears both voices.
3. **Given** the choice is off, **When** the run ends, **Then** no sound was stored and the result of each call says that it wasn't recorded.
4. **Given** a recorded call that no judge failed, **When** the run has ended, **Then** the editor finds it under **Recorded calls** and can open and play it like a failed one.
5. **Given** a run without voice callers, **When** the editor starts it, **Then** the choice isn't offered.
6. **Given** the editor recorded the last run, **When** they start another one, **Then** the choice is off again.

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
- Another call of the same caller, or another run, has started since: the pages show the newer one, and the earlier recordings expire.
- Two players on one page: starting one stops the other.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Choice**: Before a call of a voice caller, and before a Quality run with at least one voice caller, the editor can choose **Record the calls**. It is off each time, is never saved for a caller or person, and says that the recordings are deleted after 30 days.
- **FR-002 When it's offered**: The choice is offered only if the environment records, recording can be reached and the runtime can record simulated calls. Recording can be reached if the runtime answers and says that it can record. The storage isn't checked: if it fails after that, FR-005 and FR-006 apply. Otherwise the pages work as today.
- **FR-003 What is recorded**: With the choice on, each voice call of the call or run is recorded once, with both voices, on the side that answers the call. The side of the simulated caller is never recorded, and the runtime keeps refusing it. Without the choice, and for text, nothing is recorded. The runtime records only a call whose signed permit asks for it. For calls whose starter chose it, this replaces the answer to [Q2 of spec 363](../363-voice-callers/spec.md#clarifications), which said that the sound is never recorded; for all other calls that answer stays.
- **FR-004 Playing**: The result of a recorded call has the player of Test Lab, with play, pause and jump. There is no second player. On Quality, every recorded call of the shown run can be opened, also one that no judge failed.
- **FR-005 Missing recordings**: The result of a voice call without a playable recording says so in one sentence, as in story 3. Expired, deleted and never stored recordings share one sentence, because the server deliberately doesn't tell them apart.
- **FR-006 No effect on the call**: A refused, failed or incomplete recording changes neither the call, its transcript, its scores nor the result of the run.
- **FR-007 Listening**: Testers and editors can play the recordings of calls and runs that they can open. The rules for listening stay as they are: the server checks the role, not the run. A run on a draft can be opened only by its starter, so nobody else sees its player or the IDs of its recordings. A tester or editor who knows such an ID could still play it. This is accepted because the ID is long and random, no page or answer shows it to anybody else, and one person uses `int` with made-up data. It has to be checked again before other people get access (#297).
- **FR-008 Deleting**: Only the starter can delete. On the pages this takes a question, and always covers all recordings of the call or run together. This describes the pages: the API also lets the starter delete a single recording, under the same checks. It is possible for the call or run that the page shows, once it has ended and its recordings are stored. The results stay. The server checks this, not only the page.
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
- The changed boundaries need independent reviews of security and privacy by the constitution. They are deferred: an independent agent reviews the finished code before images with this feature go to `int`. @marvinbuss arranges this and records it in #267, and the approval of the plan names the deferral. The reviews by the owners stay due before other people get access (#297).

## Out of scope

The conversations list, real callers, telephony, recordings of text, downloads, new settings or Azure resources, another lifetime, access for more people, deleting a single call of a run, and voice calls in **Run all callers**.
