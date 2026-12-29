# Feature Specification: Test Lab: play and delete a recorded session

**Feature Branch**: `copilot/feature-console-v2-play-delete`

**Issue**: #521

**Created**: 2026-12-28

**Status**: Draft

**Input**: [Console v2 · Test Lab: play and delete a recorded session](https://github.com/PerfectThymeTech/allegro/issues/521): a tester can record a voice session, but no page plays the recording. Add playing and deleting to Test Lab, so that recording can be switched on in `int` (#267).

**Observed today**: Test Lab offers **Record this session** and says "Only you can play it", but no page plays or deletes the recording.

**Expected**: the panel of the ended session plays and deletes it, also after a reload.

```sdd-scope
{
  "repair": false,
  "expected": "In Test Lab, a tester can play and delete the recording of a voice session that just ended and their last ten recordings after a reload, and the runtime can create and extend recordings but not replace them",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Testers get a new part in the Session tab of Test Lab and a new text while a session is recorded"},
    "intentChanged": {"value": "yes", "fact": "Recordings can be played and deleted on a page for the first time, and Test Lab says Recording is on instead of This session is recorded"},
    "interaction": {"value": "yes", "fact": "A player, a list, a delete question, and texts for waiting, incomplete, missing and failed"},
    "interface": {"value": "no", "fact": "The issue keeps the existing addresses under /v1/recordings without a change"},
    "data": {"value": "yes", "fact": "The browser remembers the last ten recordings of each user; nothing new is stored on the server"},
    "access": {"value": "yes", "fact": "The runtime's right to replace a stored recording is removed if creating and extending work without it; who may play and delete stays the same"},
    "security": {"value": "yes", "fact": "The storage right of the runtime changes, and the server keeps checking the tester for every request"},
    "privacy": {"value": "yes", "fact": "A tester's recorded voice becomes playable on a page, and the browser keeps the ids and start times of recordings"},
    "breaking": {"value": "no", "fact": "No address, setting or stored format changes, and recording stays off in every environment"},
    "destructive": {"value": "yes", "fact": "A tester can delete a recording for good after confirming a question"},
    "irreversible": {"value": "yes", "fact": "A deleted recording has no copy and can't be restored"}
  }
}
```

Acceptance scenarios: new cases for a recording that is ready, not ready, incomplete, not stored, deleted, somebody else's and remembered after a reload, listed under the user stories below.

Visual decision: a "Recording" part at the top of the Session tab in Test Lab, above the session facts. Reading order: the recording of the session that just ended (its state or its player, the length and the deletion day, then Delete), then "Earlier recordings", newest first, each with the same player. It uses the existing v2 components, and there is no new page or tab.

Diagram decision: not required

## Clarifications

### Session 2026-12-28

Round 1, presentation P521C1, [answer](https://github.com/PerfectThymeTech/allegro/pull/523#issuecomment-8167717840) by @marvinbuss:

- Q: May the browser remember when each recording started, next to its ID? → A: Yes, the ID and the start time, nothing else. (Q1: FR-001, FR-006, FR-007)
- Q: How long after the end of a session should the page wait before it says that the recording couldn't be stored? → A: One minute. The sentence says that the recording couldn't be found, and that it may still show up after a reload. (Q2: FR-002, FR-003)
- Q: Should the page check the earlier recordings only when the tester opens the Session tab? → A: Yes, only then. (Q3: FR-007, FR-009)
- Q: What does the page say when the server knows that it stored no sound? → A: At once and in one sentence that the recording couldn't be stored, without a hint about a reload. (FR-003) (agent decision Q4)

The same comment adds one rule for FR-012: if finishing a recording needs the wider right, for example for its metadata, the role stays as it is and one sentence says so.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Listen again to the call I just made (Priority: P1)

A tester ends a recorded voice session and plays it in the panel of that session.

**Why this priority**: The page promises that the tester can play the recording. Without this, recording has no use.

**Independent Test**: Record a session, end it, and play it from the Session tab.

**Acceptance Scenarios**:

1. **Given** a voice session with **Record this session** has ended and its recording is ready, **When** the tester opens the Session tab, **Then** it shows play and pause, a position to jump to, the length and the day on which the recording is deleted.
2. **Given** the recording isn't ready yet, **When** the session has ended, **Then** the tab says so and shows the player as soon as the recording is there, without a reload.
3. **Given** the recording isn't there one minute after the session ended, **When** the minute is over, **Then** one sentence says that it couldn't be found and may still show up after a reload, and there is no player.
4. **Given** the recording is incomplete, **When** it is shown, **Then** the stored part can be played and one sentence says that it is incomplete.
5. **Given** the tester starts a session with the choice on and the server accepts it, **When** the session runs, **Then** the page says "Recording is on" and doesn't promise that storing works.

### User Story 2 - Delete a recording I don't need (Priority: P1)

A tester removes a recording before its 30 days are over.

**Why this priority**: The recording holds the tester's voice, so they need control over it.

**Independent Test**: Delete a recording, reload, and look for it.

**Acceptance Scenarios**:

1. **Given** a recording, **When** the tester chooses **Delete** and confirms the question, **Then** it disappears and stays away after a reload.
2. **Given** the question is open, **When** the tester cancels it, **Then** nothing is deleted and the focus returns to **Delete**.
3. **Given** the server can't delete the recording, **When** the tester has confirmed, **Then** the recording stays, one sentence says that it wasn't deleted, and the tester can try again.

### User Story 3 - Find my last recordings after a reload (Priority: P2)

A tester comes back to Test Lab in the same browser and plays an earlier recording.

**Why this priority**: It makes recordings useful beyond the moment, but listening right after the call comes first.

**Independent Test**: Record more than ten sessions, reload, and compare the list. Sign in as somebody else and look again.

**Acceptance Scenarios**:

1. **Given** twelve recorded sessions in this browser, **When** the tester reloads, **Then** the last ten can be played and the two oldest aren't listed.
2. **Given** a remembered recording was deleted elsewhere, has expired or belongs to somebody else, **When** the tester opens the Session tab, **Then** it isn't in the list, and nothing hints at it.
3. **Given** another tester signs in with the same browser, **When** they open Test Lab, **Then** they see only their own recordings.
4. **Given** recording is off in the environment, **When** no recording exists, **Then** nothing of this feature shows. **When** a remembered recording still exists, **Then** it can be played and deleted.

### Edge Cases

- The session had no sound at all, so nothing was stored: after one minute the page says that the recording couldn't be found.
- The server knows that it stored no sound of the session: the page says at once that the recording couldn't be stored, without a player and without a hint about a reload.
- The server refuses the request to record: the page says "This session is not recorded.", as today, and nothing is remembered.
- The tester leaves the page while the session runs: the recording appears in the list the next time, if it was stored.
- The server gives the same answer for "not ready", "not stored", "deleted" and "somebody else's". Only time tells the first two apart, so the page says "couldn't be found" and never guesses the reason.
- The server is busy or can't be reached: the page says that the recording can't be loaded right now and offers a retry. It doesn't call the recording missing or forget it.
- A recording is deleted or expires while it plays: playing stops and the entry disappears at the next request that finds it gone.
- A new session starts while a recording plays: playing stops, so that the microphone doesn't pick it up.
- The browser refuses to store anything: the recording of the current session still works until the page is left.
- The eleventh recording pushes the oldest out of the browser's list. That one stays on the server until its 30 days are over, and no page can play or delete it.
- The remembered data is damaged: it is ignored, and the page still works.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: After a recorded voice session ends, the Session tab MUST show its recording with play and pause, a position to jump to, the length and the day of deletion.
- **FR-002**: While the recording isn't ready, the tab MUST say so and MUST show the recording as soon as it is there, without a reload.
- **FR-003**: If the recording isn't there one minute after the session ended, the tab MUST say in one sentence that it couldn't be found and may still show up after a reload. If the server knows that no sound was stored, the tab MUST say in one sentence that it couldn't be stored.
- **FR-004**: The stored part of an incomplete recording MUST be playable, and one sentence MUST say that it is incomplete.
- **FR-005**: **Delete** MUST ask first. After confirmation the recording MUST be gone, also after a reload. If deleting fails, the page MUST say so and keep the recording.
- **FR-006**: The browser MUST remember only the last ten recordings, separately for each user. It MUST keep the ID and the start time of each one and nothing else: no audio, no storage address and no conversation content.
- **FR-007**: After a reload, the tab MUST list the remembered recordings that the server still gives to this tester, newest first, and leave out all others without a hint. It MUST ask the server about them only when the tester opens the Session tab. The recording of the session that just ended is checked right after the end.
- **FR-008**: While a session is recorded, Test Lab MUST say "Recording is on" and MUST NOT promise that storing works.
- **FR-009**: Where recording is off, nothing of this feature MUST show, except recordings that still exist.
- **FR-010**: Only the tester who recorded MUST be able to play and delete, and the server MUST check it for every request. The addresses under `/v1/recordings` MUST stay as they are.
- **FR-011**: No storage address MUST reach the browser, and no audio MUST reach a log.
- **FR-012**: The runtime MUST be able to create and extend a recording but not to replace one. If creating, extending or finishing needs the wider right, the role stays as it is, and the infrastructure code and `docs/security.md` MUST say why in one sentence.
- **FR-013**: Everything MUST work with the keyboard and a screen reader, in both themes and at a width of 320 px. State changes MUST be announced without moving the focus.
- **FR-014**: Playing MUST stop when a new session starts. At most one recording MUST play at a time.
- **FR-015**: Tests MUST cover not ready, incomplete, deleted, somebody else's and a reload, with one browser test.
- **FR-016**: The documentation of Test Lab, the recording operations and the security controls MUST describe the new behavior in the same change.

### Key Entities

- **Recording**: the stored sound of one voice session in Test Lab, with the tester as its owner. It is ready, incomplete or not available, and it is deleted 30 days after it started.
- **Remembered recording**: an entry in this browser for one user, with the ID and the start time of a recording. It gives no right to it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In the test, a tester starts playing the ended session with at most two actions after its recording is ready.
- **SC-002**: A deleted recording shows up in 0 places after a reload.
- **SC-003**: After twelve recorded sessions and a reload, exactly the last ten can be played.
- **SC-004**: A second tester in the same browser sees 0 recordings of the first.
- **SC-005**: 0 storage addresses reach the browser, and 0 audio bytes reach a log.
- **SC-006**: The accessibility check finds 0 violations in both themes and at 320 px.

## Out of scope

- Recordings of simulated callers and quality runs.
- A list of all recordings on the server, downloads, and saving into a dataset.
- Switching recording on in any environment (#267).
- The Test page of the old console. It keeps its texts and gets no player.

## Assumptions

- The issue settles these points: the existing addresses, the last ten for each user, the narrower right, and the scope of the tests.
- Playing an incomplete recording follows FR-013 to FR-016 and the playback scenarios of [feature 122](../122-test-voice-recordings/spec.md), which this feature uses without changing them.
- Both voices play together. The issue asks for no choice between them.
- The day of deletion is 30 days after the start, shown as a date in the tester's time zone. The server doesn't send it.
- The line before a session starts stays as it is. It becomes true with this feature.
- Azure documents creating a new blob without the right to overwrite only for block blobs. Recordings are append blobs, so the plan checks whether this holds for them too (FR-012).
- [#519](https://github.com/PerfectThymeTech/allegro/issues/519) creates the storage in `int`. This feature doesn't need it for its tests.
