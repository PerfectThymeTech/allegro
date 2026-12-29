# Feature Specification: Console v2 · Datasets: generated speech and variants

**Feature Branch**: `copilot/feature-console-v2-datasets-generated-speech-varia`

**Issue**: #356

**Created**: 2026-12-29

**Status**: Draft

**Input**: [Console v2 · Datasets: generated speech and variants](https://github.com/PerfectThymeTech/allegro/issues/356): let an editor generate spoken cases from text cases, and make variants of spoken cases with other voices, speeds and background noise.

**Observed**: Spoken cases exist only where an editor recorded and uploaded a clip for each one (#318). Covering several voices, speeds and noises by hand takes too long.

**Expected**: An editor starts one job on a dataset. It adds a spoken case for each text case, or variants of the spoken cases, all together in one new version.

```sdd-scope
{
  "repair": false,
  "expected": "An editor can generate spoken cases from the text cases of a dataset and make variants of its spoken cases, follow and cancel the work, and get all new cases in one new version or none",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get two new actions, a dialog and a progress display on the Datasets page"},
    "intentChanged": {"value": "yes", "fact": "Issue 318 left speech made by a model and variants out of scope; this issue adds them"},
    "interaction": {"value": "yes", "fact": "Adds buttons, a dialog with choices and a count, progress and Cancel"},
    "interface": {"value": "yes", "fact": "The runtime gets a new operation that turns the text of a case into speech for the console"},
    "data": {"value": "yes", "fact": "Stores generated clips, new cases and the state of a job, and deletes the clips of a failed or canceled job"},
    "access": {"value": "no", "fact": "Uses the existing editor and tester roles and the existing Azure roles"},
    "security": {"value": "yes", "fact": "A new operation calls a paid model with text from the console, so only editors may cause it and its size and number are limited"},
    "privacy": {"value": "yes", "fact": "The made-up text of cases goes to the speech model, and the generated voices are stored; neither may appear in logs or audit records"},
    "breaking": {"value": "no", "fact": "Existing cases, clips and versions keep working, and without the speech model the page works as today"},
    "destructive": {"value": "yes", "fact": "Clips of a failed or canceled job are deleted; no saved version uses them"},
    "irreversible": {"value": "no", "fact": "New cases come in a new version and can be removed; deleted clips can be generated again"}
  }
}
```

Acceptance scenarios: generate speech; make variants with the count shown first; progress and one new version; cancel, failure and restart; second start; speech model missing; tester refused, listed under the user stories below.

## Clarifications

### Session 2026-12-29

- Q: How many spoken cases does each text case get when several voices are chosen? (Q1, FR-001, FR-003) → A: One. The chosen voices take turns. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171579827), P356-1)
- Q: What does the number of variants mean with several voices, speeds and noises? (Q2, FR-002, FR-003) → A: Variants per case, each a different combination, spread evenly over the choices. If more are asked for than there are combinations, the dialog says how many are possible and **Start** stays off. The same variant is never made twice. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171579827), P356-1)
- Q: Which cases does one start cover? (Q3, FR-001, FR-002, FR-004) → A: All text cases, or all spoken cases that aren't variants. Being a variant is stored with the case, and versions without that information stay valid. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171579827), P356-1)
- Q: Can the editor choose an accent? (Q4, FR-001, FR-002) → A: Yes, one optional text field with the length and check of a simulated caller's accent. The model gets it as data beside the text, never as an instruction that could change what is read. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171579827), P356-1)
- Q: What happens when someone saves the dataset while its job runs? (Q5, FR-008) → A: The new cases go into the latest version, through the existing save with its check for a newer version, tried again a few times. If the dataset would get too large, the job fails and its clips go. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171579827), P356-1)
- Q: Which cost does the dialog show? (FR-003) → A: The number of new cases and of spoken minutes, no money. One job makes at most 200 cases. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171579827), P356-1)
- Q: Which speeds are there? (Q6, FR-002) → A: Slow, normal and fast. The model takes a description and no exact rate. (agent decision Q6)
- Q: What happens with a case whose speech would be longer than a clip may be? (Q7, FR-003) → A: The dialog names how many such cases there are and **Start** stays off, so nobody waits for a job that must fail. (agent decision Q7)
- Q: Does "never twice" also count variants of earlier jobs? (Q8, FR-002) → A: Yes. A variant that the dataset already has isn't made again. Q9 says how it's recognized. (agent decision Q8)
- Q: How is a variant recognized, and does the accent count? (Q9, FR-002, FR-015) → A: By its mark, the same content and the differences at the end of its name, because names can repeat and originals can be renamed. Another accent is another variant. A name shows at most the first 40 characters of the accent, because a name has at most 128. (agent decision Q9)

Visual decision: the two actions sit below the list of cases next to **Add case**, as in the issue's mockup. The dialog reads top to bottom: voices, speeds, background noise, accent, variants per case, then the number of new cases and spoken minutes right above **Start**, which stands out first. While a job runs, a progress bar with "12 of 40" and **Cancel** takes the place of the two actions.

Diagram decision: required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Turn text cases into spoken ones (Priority: P1)

As an editor, I turn the text cases of a dataset into spoken ones without recording anything.

**Why this priority**: It's the quickest way to get spoken cases, and variants need spoken cases to start from.

**Independent Test**: Take a dataset with text cases, choose voices, start, and play the new cases.

**Acceptance Scenarios**:

1. **Given** a dataset with text cases, **When** an editor chooses voices, sees the number of new cases and spoken minutes and starts, **Then** each text case gets one spoken version, with the voices taking turns, that keeps its scenario and expected outcome.
2. **Given** a job runs, **When** the editor looks at the dataset, also after leaving the page and coming back, **Then** the page shows how many of the new cases are done and offers **Cancel**.
3. **Given** all cases are done, **When** the job ends, **Then** all new cases are in one new version, and the earlier cases are unchanged.
4. **Given** the model speaks other words than the text, **When** a second try differs too, **Then** the case counts as failed and the job fails.

### User Story 2 - Make variants of spoken cases (Priority: P1)

As an editor, I make variants of spoken cases with other voices, speeds and background noise.

**Why this priority**: It's the reason for the issue: callers differ, and what the assistant should do doesn't.

**Independent Test**: Take a dataset with spoken cases, choose two voices, two speeds, one noise and three variants per case, and compare the new cases with the announced number.

**Acceptance Scenarios**:

1. **Given** spoken cases, **When** the editor chooses voices, speeds, noise and a number of variants per case in **Make synthetic variants**, **Then** the dialog shows how many new cases and spoken minutes that makes before anything starts.
2. **Given** the job is done, **When** the editor opens the new version, **Then** it has exactly the announced number of new cases.
3. **Given** a variant, **When** the editor reads it, **Then** its name says how it differs, for example its voice, speed and noise, and its scenario, transcript and expected outcome are those of the original.
4. **Given** two voices, one speed and one noise, **When** the editor asks for three variants per case, **Then** the dialog says that two are possible and **Start** is off.
5. **Given** a dataset that already has variants, **When** the editor makes variants again, **Then** none is made from a variant.

### User Story 3 - Stop or fail without leftovers (Priority: P1)

As an editor, I can cancel, and a job that didn't finish leaves nothing behind.

**Why this priority**: A half-filled dataset would give wrong evaluation results.

**Independent Test**: Cancel one job and break another halfway, then compare the dataset's versions and the stored clips with those before the start.

**Acceptance Scenarios**:

1. **Given** a running job, **When** an editor cancels it or it fails, **Then** no version is made, its clips are deleted, and the page says what happened.
2. **Given** a job for a dataset, **When** an editor starts another one for the same dataset, **Then** the second start is refused with a reason.
3. **Given** the app restarts during a job, **When** it is back, **Then** the job counts as failed, with the same result as any other failure.

### User Story 4 - See why it isn't available (Priority: P2)

As an editor or tester, I understand why I can't start.

**Why this priority**: Most environments don't have the speech model yet.

**Independent Test**: Open the page without the speech model as an editor, and with it as a tester, and try to start in both cases, also past the page.

**Acceptance Scenarios**:

1. **Given** the environment has no model for speech, **When** an editor opens a dataset, **Then** both buttons are off and say why.
2. **Given** a tester, **When** they open a dataset or call the server directly, **Then** nothing can be started or canceled.

### Edge Cases

- The new cases would exceed the 200 cases of a dataset: the dialog says so and the start is refused. If the dataset has grown in the meantime, or the new version would be too large, the job fails.
- Someone saves the dataset during a job: the new cases are added to that newer version.
- The dataset already has some variants of a case from an earlier job: those combinations count as made and are left out. The dialog says how many are still possible. Cases with the same content share their combinations, because their variants would be the same.
- The dataset has no text case, or no spoken case that isn't a variant: the matching button is off and says why.
- The dataset is archived during a job: the job fails.
- The speech model is unreachable or refuses a text: the job fails with a reason that doesn't quote the text.
- The speech of a case would be longer than the 10 minutes of #318: **Start** is off and the dialog says why. If a clip gets longer than estimated, the case counts as failed.
- Someone cancels while the new version is being saved: either the version is complete or there is none.
- Someone cancels while a case is being spoken: its clip is deleted as soon as it's there.
- Deleting a clip fails: the existing clean-up deletes it within 24 hours.
- A name gets too long: the original part is shortened. A name for speech from a text case already exists: a number is added.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Generate speech**: Editors MUST be able to choose one or more voices and have one spoken version made for each text case of a dataset. The voices MUST take turns over the cases. The new case MUST have one clip that speaks all turns in order.
- **FR-002 Variants**: Editors MUST be able to make variants of the spoken cases of a dataset by choosing voices, speeds (slow, normal, fast), background noise and a number of variants per case. Each variant of a case MUST have a different combination of voice, speed, noise and accent, spread evenly over the choices. A combination that the dataset already has for a case MUST NOT be made again. More variants than the combinations left MUST NOT be startable. Variants MUST NOT be made of variants.
- **FR-003 Count first**: Before a start, the dialog MUST show how many new cases and about how many spoken minutes it makes, without money. A finished job MUST add exactly that number of cases. One job MUST make at most 200 cases, and the dataset MUST NOT get more than its 200.
- **FR-004 What stays**: A new case MUST keep the scenario, the transcript and the expected outcome and agent of its original. Its name MUST say how it differs. A variant MUST be stored as one, and dataset versions without that information MUST stay readable.
- **FR-005 Right words**: The spoken words MUST match the text of the case, apart from case and punctuation. If they differ, the system MUST try once more and then count the case as failed.
- **FR-006 Background noise**: The choices MUST be the sounds and levels of #492, and none.
- **FR-007 Progress and cancel**: While a job waits or runs, the page MUST show its progress and offer **Cancel** to editors, also after a reload.
- **FR-008 All or nothing**: All new cases MUST be added in one new version on top of the latest one, also if someone saved the dataset meanwhile. If any case fails, the cases no longer fit, or the job fails or is canceled, no version MUST be made.
- **FR-009 No clip left**: The clips of a job that failed or was canceled MUST be deleted at once. If that isn't possible, the existing clean-up MUST delete them within 24 hours.
- **FR-010 One at a time**: One job at a time MUST run. A second start for a dataset with a waiting or running job MUST be refused.
- **FR-011 Availability**: Without the speech model or without audio storage, both actions MUST be off and say why, and the server MUST refuse a start.
- **FR-012 Roles**: Only editors MUST be able to start and cancel. The server MUST check this. Testers can see the progress.
- **FR-013 Private content**: Case text, transcripts, case names and audio MUST NOT appear in logs or audit records.
- **FR-014 Documents**: The documents MUST describe the feature, its limits, its data flow and its clean-up, with the Evaluation Module diagram updated.
- **FR-015 Accent**: Both dialogs MUST offer one optional accent, with the length and check of a simulated caller's accent. It applies to all new cases of the start and shows in their names, shortened to 40 characters. The model MUST get it as data beside the text, never as an instruction.

### Key Entities

- **Job**: belongs to one dataset, with the chosen voices, speeds, noise and accent, its progress, its state (waiting, running, finished, failed or canceled) and a fixed reason for a failure.
- **Generated case**: an audio case as in #318, with one generated clip.
- **Variant**: a generated case that is marked as a variant, so that later starts leave it out.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor turns a dataset of text cases into spoken ones with one start and no recording.
- **SC-002**: The number shown before the start equals the number of new cases in every finished job.
- **SC-003**: After every failed or canceled job, the dataset has no new version from it, and none of the job's clips remain.
- **SC-004**: Every start by a tester, without the speech model, or for a dataset that already has a job is refused.
- **SC-005**: No case text, name or transcript appears in any log or audit record of a job.

## Out of Scope

- Variants of recorded calls (#273).
- Cost figures, until unit prices are configured.
- A separate worker service or a general framework for jobs.
- A new Azure resource, key or role, and switching the speech model on in any environment.
- Running spoken cases in test runs. They stay left out, as in #318.

## Assumptions

- Text cases stay. The spoken versions are added next to them.
- A start for another dataset waits in line, with the same limit of five waiting jobs as the runs of #126.
- One failed case fails the whole job, because the issue asks for all or nothing.
- A variant is always spoken by the model from the transcript. The original clip isn't changed or mixed, also if someone uploaded it.
- The dialog for text cases offers voices and an accent, but no speeds or noise. They come with variants.
- The spoken minutes are an estimate from the length of the text and the speed, because nothing is generated before the start.
- A second start for the same dataset makes spoken versions of all its text cases again. The dialog shows the number first.
- The generated clip has the format of #318 and is stored, checked and played in the same way.
- One start makes at most 200 cases, and each is tried at most twice.
- The speech model of #520 and the sounds of #492 are merged. Merging this feature activates nothing.
- The independent security and privacy review waits for #273 and is due before the speech model is switched on in an environment. For `int` with one person and made-up data, an independent review agent does it before the feature gets there (#514, option A).
