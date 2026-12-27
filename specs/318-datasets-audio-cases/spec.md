# Feature Specification: Console v2 · Datasets: audio cases

**Feature Branch**: `copilot/feature-console-v2-datasets-audio-cases`

**Issue**: #318 · Part of [Console v2 #176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Created**: 2026-12-27

**Status**: Draft

**Observed**: A dataset case holds typed text only, so a spoken conversation can't be
tested the same way every time.

**Expected**: An editor adds a made-up audio clip with its transcript to a dataset
case. Editors and testers play it in the app. Unused clips disappear by themselves.

```sdd-scope
{
  "repair": false,
  "expected": "An editor adds a made-up WAV clip with a typed transcript to a dataset case, editors and testers play it through the app, unused clips are deleted within 24 hours, and test runs leave audio cases out and say how many.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Issue #318 adds an upload and a player that editors and testers use."},
    "intentChanged": {"value": "yes", "fact": "specs/130-datasets-page/spec.md leaves audio cases and playback out and assigns them to #318; specs/126-evaluation-runs/spec.md knows no audio cases."},
    "interaction": {"value": "yes", "fact": "New file choice and transcript when adding a case; new duration, play button and transcript in the case rows."},
    "interface": {"value": "yes", "fact": "The app starts to accept clips and to play them back to the browser, and the estimate and start of a run report the cases they leave out."},
    "data": {"value": "yes", "fact": "A stored case can refer to a clip, and clips are the first content of the private evaluation container. Stored versions without clips stay as they are."},
    "access": {"value": "no", "fact": "The roles of #119 stay: editors change, editors and testers read. Issue #318 leaves the storage access rights to #273."},
    "security": {"value": "yes", "fact": "The server starts to accept an untrusted binary file of up to 30 MB and to stream stored files to signed-in users."},
    "privacy": {"value": "yes", "fact": "The app starts to store voices. Issue #318 allows made-up clips only; recorded calls and real personal data stay refused until the review in #273."},
    "breaking": {"value": "no", "fact": "Text cases, the import and existing versions keep working; a dataset without audio cases runs as before."},
    "destructive": {"value": "yes", "fact": "Clips that no saved version uses are deleted automatically within 24 hours."},
    "irreversible": {"value": "no", "fact": "Only clips that were never saved are deleted, and the editor can upload them again. The feature is off in every environment."}
  }
}
```

Acceptance scenarios: add an audio case; refused clips; play and seek; tester, no role and missing setting; upload never saved; run with audio cases; import line with several invalid turns.

## Clarifications

Visual decision: the closed case row reads top to bottom: case name with the duration, transcript, expected outcome, with the play button at the right edge; the case name stands out first; the form asks for the clip before the transcript
Diagram decision: not required

### Session 2026-12-27

Copilot answered under the standing instruction in
[#176](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not
@marvinbuss personally: [P318C1 answers](https://github.com/PerfectThymeTech/allegro/pull/441#issuecomment-8116709307).

- Q1: How does an editor type the transcript of a clip? → A: One line for each thing the
  caller says, in place of the typed caller turns. The limits of a text case apply (FR-001).
- Q2: Where do people see how many audio cases a test run leaves out, as long as no page
  starts runs? → A: In the details of a dataset, now. The estimate of a run reports the
  number too (FR-009).
- Q3: What happens when a run includes a dataset that has only audio cases? → A: The run
  leaves it out and counts its cases. It is refused only when no text case is left at all
  (FR-009).
- Q4 (agent decision): How does the app know where the evaluation storage is? → A: The existing
  evaluation setting may hold the address of the storage in place of `enabled`. With
  `enabled`, datasets work as today, but without audio clips (FR-007).
- Q6 (agent decision): What removes unused clips once audio is switched off or this change is
  reverted? → A: The operator, within the same 24 hours, with steps in the runbook, because the
  app can't reach the storage then (FR-008).

## User Scenarios & Testing

### User Story 1 - Add a spoken case (Priority: P1)

An editor adds a made-up clip, its transcript and the expected outcome to a dataset.

**Why this priority**: This is the purpose of the feature.

**Independent Test**: Add a case with a valid clip to a dataset, then read the new version.

**Acceptance Scenarios**:

1. **Given** an editor chooses a valid clip of up to 10 minutes, types its transcript and
   saves the case, **then** the clip is stored privately, the dataset gets one new
   version and the case shows the duration of the clip.
2. **Given** a clip in another format, even with a name that ends in `.wav`, or a clip
   that is too long, too large or damaged, **then** it is refused with a message that
   says why, and nothing is stored.
3. **Given** a clip without a transcript, or a transcript that breaks the rules for the
   text of a case, **then** nothing is saved, the field says why, and the clip and the
   typed text stay.
4. **Given** the evaluation setting is missing, or a user who isn't an editor, **then** no
   clip can be uploaded, also not by a direct request to the server.

### User Story 2 - Play a clip (Priority: P1)

A tester plays the clip of a case and reads its transcript.

**Why this priority**: A clip that nobody can hear can't be checked.

**Independent Test**: Open a dataset with an audio case as a tester, play the clip and jump
to the middle.

**Acceptance Scenarios**:

1. **Given** an editor or tester uses the play button, **then** the clip plays through the
   app, and no storage address or key reaches the browser.
2. **Given** a clip is playing, **when** the user jumps to another position, **then**
   playback goes on from there.
3. **Given** a user with neither role, **then** the server refuses the clip.
4. **Given** an older version with an audio case, **then** its clip plays too, even if the
   latest version no longer has the case.

### User Story 3 - Leave no unused clips behind (Priority: P2)

A clip that was uploaded but never saved with a case disappears by itself.

**Why this priority**: Forgotten recordings must not pile up in the storage.

**Independent Test**: Upload one clip without saving and save another, let 24 hours pass on
the test clock, and check which one is left.

**Acceptance Scenarios**:

1. **Given** a clip that no saved version uses, **then** it is deleted within 24 hours of
   its upload.
2. **Given** a clip that a saved version uses, **then** it stays as long as that version,
   also after the case was removed from a later version.

### User Story 4 - Know what a test run leaves out (Priority: P2)

A tester sees how many audio cases a run won't cover.

**Why this priority**: Otherwise a passed run seems to cover cases that it never ran.

**Independent Test**: Open a dataset with text and audio cases, ask for the estimate of a run
with it and start the run.

**Acceptance Scenarios**:

1. **Given** a dataset with audio cases, **then** its details say how many of its cases are
   audio cases and that test runs leave them out.
2. **Given** datasets with text and audio cases, **when** someone asks for the estimate,
   **then** it has the number of audio cases left out, and the run that starts has only the
   text cases.
3. **Given** a run with several datasets of which one has only audio cases, **then** the run
   leaves this dataset out and counts its cases.
4. **Given** a run without any text case, **then** it is refused with the reason.

### User Story 5 - See every invalid turn of an import line (Priority: P3)

An editor fixes all invalid turns of a line at once.

**Why this priority**: Today the import names only the first one, so the editor has to
check the file again for each mistake.

**Independent Test**: Check a file with a line whose second and fourth turns are invalid.

**Acceptance Scenarios**:

1. **Given** a line with several invalid turns, **then** the import names each of them with
   its number and reason.

### Edge Cases

- The connection breaks during an upload: nothing incomplete can be played or saved. The
  editor can choose the file again.
- The storage keeps a clip, but its answer is lost: the upload says that it failed, and the
  clip is deleted as unused.
- The answer to a save is lost: the page finds out that the version with the clip is there, as
  for text cases, and saves nothing twice.
- A case is saved with a clip that is unknown, already deleted or about to be deleted: nothing
  is saved, and the editor is asked to choose the file again.
- An upload is saved while the clean-up runs: the clip of a saved version is never deleted.
- Someone else saved the dataset in the meantime: the chosen clip and the typed text stay
  for the next try, as in #130.
- The storage can't be reached: the upload or the player says so and offers another try.
  The rest of the page keeps working.
- Two clips: starting one stops the other.
- A typed case for voice only still stops a run, as in #126. Only cases with a clip are left out.

## Requirements

### Functional Requirements

- **FR-001 Audio case**: Editors can add a case with exactly one clip and a typed,
  required transcript. The transcript has one line for each thing the caller says and takes the
  place of the typed caller turns, with their limits and secret check. The other parts of a
  case stay as they are. Saving works as in #130.
- **FR-002 Clip check**: Accept only WAV with 16-bit PCM, mono, at 8, 16 or 24 kHz, up to 10
  minutes and 30 MB. The server checks the content, not the name, and converts nothing.
  Anything else is refused with a reason that an editor understands, and isn't stored.
- **FR-003 Made-up only**: The form says that only made-up audio is allowed, never recorded
  calls or voices of real customers.
- **FR-004 Private storage**: Store clips only in the private evaluation storage. The
  browser never receives a storage address or key.
- **FR-005 Playback**: Editors and testers can play the clip of a case of any version through
  the app and jump to any position.
- **FR-006 Case rows**: A case with a clip shows its duration, a play button and the
  transcript.
- **FR-007 Access**: The server checks the role on every upload and every playback:
  editors upload, editors and testers play. It refuses both if the evaluation setting is
  missing or has no address of the storage. Without the setting, Datasets is off, as today. With
  `enabled`, the page says that audio isn't available, and everything else on it works.
- **FR-008 Unused clips**: Delete a clip that no saved version uses within 24 hours of its
  upload. Never delete a clip that a saved version uses.
- **FR-009 Test runs**: A run leaves audio cases out, also a dataset that has nothing else.
  It is refused only when no text case is left at all. The details of a dataset say how many
  of its cases are audio cases and that test runs leave them out. The estimate of a run
  reports the number too.
- **FR-010 Import**: The import stays text only. It names every invalid turn of a line, not
  only the first.
- **FR-011 Logs**: Never put audio, transcripts, file names or names of cases into logs,
  audit records or addresses.
- **FR-012 Reading**: Adding and playing work by keyboard, in both themes and at 320 px
  width, and meet WCAG 2.2 AA.

### Key Entities

- **Audio case**: A case with one clip. Its transcript is what the caller says in the clip.
- **Clip**: A made-up recording with a duration. It never changes after the upload.

## Success Criteria

### Measurable Outcomes

- **SC-001**: An editor can add a 10-minute clip and hear it again without leaving the page.
- **SC-002**: Every wrong, damaged, too long or too large test file is refused, and the
  storage holds nothing of it.
- **SC-003**: 24 hours after the last upload, every clip in the storage belongs to a saved
  version, and every saved clip still plays.
- **SC-004**: No request without the needed role or the setting stores or returns audio.
- **SC-005**: One keyboard-only journey through adding a spoken case and playing it passes in
  both themes.

## Assumptions

- Out of scope: running audio cases, speech made by a model and variants (#356), import of
  clips, and recorded calls, which wait for the review in #273.
- An audio case always has the channel *Voice*, because it can't run as text.
- As in #130, a case can't be edited in place. To give an existing text case a clip, an
  editor removes it and adds it again.
- Saved versions are never deleted today, so neither are their clips. #273 decides on an
  expiry before the feature is switched on.
- The app must run with audio on for the clean-up to happen. If it was stopped, it catches up
  after the start. If audio is switched off or this change is reverted, the operator deletes the
  unused clips within the same 24 hours, with the steps in the runbook.
- No new diagram. The existing Evaluation Module diagram in `docs/architecture.md` gets the
  clips.
- No page starts test runs yet. The page of #169 will show the number from the estimate.
- Merging activates nothing. #297 covers the v2 shell; #273 covers the evaluation setting, the
  access rights and the reviews.
