# Feature Specification: Console v2 Channels voice samples

**Feature Branch**: `copilot/add-play-button-to-voice-cards`

**Issue**: #152 · Parent #176 · Depends on #137 (merged)

**Created**: 2026-12-26

**Status**: Draft

**Input**: Add a play button to each voice card on Channels, so an editor hears
a short sample before choosing a voice.

Today an editor chooses a voice by name, language and description only. The
card shows a play icon that does nothing. Expected: the editor presses play on
a card and hears that voice say one sentence, without changing the selection.

```sdd-scope
{
  "repair": false,
  "expected": "An editor plays and stops a short sample on each voice card without changing the selected voice, and a card without a playable sample says so.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors see and use a new button on every voice card."},
    "intentChanged": {"value": "yes", "fact": "Issue #152 asks for playable samples; spec 137 FR-002 keeps the play icon decorative."},
    "interaction": {"value": "yes", "fact": "Each voice card gains a play and stop button beside its selection."},
    "interface": {"value": "yes", "fact": "The management app serves sample files to the signed-in browser, which it does not do today."},
    "data": {"value": "no", "fact": "Samples are fixed files shipped with the app; no stored record or setting changes."},
    "access": {"value": "no", "fact": "Samples use the existing editor role check; nobody gains or loses a role or page."},
    "security": {"value": "no", "fact": "The existing signed-in session and role check guard the files; no new credential, provider or trust boundary."},
    "privacy": {"value": "no", "fact": "Samples are synthetic speech from one fixed sentence per language, without prompt, caller text or setting."},
    "breaking": {"value": "no", "fact": "The selection, publishing and the legacy Settings page stay as they are."},
    "destructive": {"value": "no", "fact": "Playing a sample changes nothing; new clips replace old ones through a reviewed pull request."},
    "irreversible": {"value": "no", "fact": "The button and the files can be reverted with the pull request that added them."}
  }
}
```

Acceptance scenarios: US1 1-5, US2 1-3 and US3 1-3 below are new cases.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Hear a voice before choosing it (Priority: P1)

An editor presses play on a voice card and hears the voice say one sentence.

**Why this priority**: It is the purpose of the feature. A name and a
description don't tell an editor how a voice sounds.

**Independent Test**: With a sample in place, press play on a voice that isn't
selected, hear it, and check that the selection and the unpublished changes are
the same as before.

**Acceptance Scenarios**:

1. **Given** the page opens, **when** the editor does nothing, **then** nothing
   plays.
2. **Given** a voice card, **when** the editor presses play, **then** its sample
   plays, the button becomes Stop and the selected voice doesn't change.
3. **Given** a playing sample, **when** the editor presses Stop or the sample
   ends, **then** it is silent and the button becomes Play again.
4. **Given** a voice without a sample, or one that can't be played, **then** its
   card says "Sample unavailable" and choosing voices, editing and publishing
   keep working.
5. **Given** a user without the editor role, **when** they ask for a sample,
   **then** it is refused.

### User Story 2 - Compare voices (Priority: P1)

An editor plays one voice after the other to compare them.

**Why this priority**: Two voices at once can't be compared, and a sample that
plays on after leaving the page is a nuisance.

**Independent Test**: Start one sample, start a second, then leave the page.
At most one sample plays at any time, and none after leaving.

**Acceptance Scenarios**:

1. **Given** a playing sample, **when** the editor starts another, **then** the
   first stops and its button becomes Play again.
2. **Given** a playing sample, **when** the editor leaves the page, **then** it
   stops.
3. **Given** a playing sample, **when** its card disappears because of the
   language filter or another section, **then** it stops.

### User Story 3 - Create the samples (Priority: P2)

A maintainer with access to the Azure deployment runs a script that creates one
clip per voice, listens to the clips and adds them to the app.

**Why this priority**: The page works without the clips, but is only useful once
they exist.

**Independent Test**: Run the script against a stand-in for the model and check
the clips, their length limit and the text that was sent.

**Acceptance Scenarios**:

1. **Given** the voice catalog, **when** the maintainer runs the script,
   **then** it creates one clip per voice, using the fixed sentence of that
   voice's language.
2. **Given** a failed clip or one longer than 8 seconds, **then** the script
   names the voice, reports a failure and keeps any earlier clip of that voice.
3. **Given** a changed voice model, **when** the maintainer runs the script
   again, **then** the new clips replace the old ones.

### Edge Cases

- A voice joins the catalog after the last script run: its card says "Sample
  unavailable" until the script runs again.
- The editor starts samples quickly one after the other: only the last one plays.
- The session ends while the page is open: the sample is refused and the card
  says "Sample unavailable"; the app handles the sign-in as it does today.
- The conversation service is unreachable: the page shows no voice cards, as
  today, so it offers no samples.
- The voice model says something other than the sentence: the listening
  maintainer rejects the clip before it is added.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Each voice card on the Console v2 Channels page MUST have a play
  button that is separate from choosing the voice. Playing or stopping MUST NOT
  change the selected voice, the unpublished changes or the publishing state.
- **FR-002**: While a sample plays, its button MUST be a Stop button. When the
  sample ends or is stopped, the button MUST become Play again.
- **FR-003**: At most one sample MUST play at a time. A sample MUST stop when
  another starts, when its card is no longer shown and when the editor leaves
  the page. Nothing MUST play without a press.
- **FR-004**: A card whose voice has no sample, or whose sample can't be played,
  MUST say "Sample unavailable". Everything else on the page MUST keep working.
  [NEEDS CLARIFICATION: Q3, is a missing sample shown when the page opens or
  only after a press?]
- **FR-005**: Samples MUST be available only to signed-in users with the editor
  role, checked by the server for each request. Everyone else is refused.
- **FR-006**: The button MUST work by keyboard and touch, name its voice and its
  action for assistive technology, and meet the existing contrast rules in both
  themes. "Sample unavailable" MUST be text, not colour alone.
- **FR-007**: A script MUST create one clip per voice of the catalog with the
  Azure voice deployment that Allegro already uses. A clip is at most 8 seconds
  long and holds one fixed sentence, the same for every voice of a language. The
  script MUST NOT send a prompt, caller text or setting from Allegro.
  [NEEDS CLARIFICATION: Q4, which sentence do the voices say?]
- **FR-008**: The script MUST name each voice whose clip failed or is too long,
  and MUST keep that voice's earlier clip. A person MUST listen to every clip
  before it is added to the app.
- **FR-009**: The page and the script MUST be able to ship before the clips.
  [NEEDS CLARIFICATION: Q5, how is the second step, adding the clips, tracked?]

### Key Entities

- **Sample**: one short clip of synthetic speech for one voice of the catalog.
  It ships with the app and holds no customer or caller data.
- **Sample sentence**: the fixed sentence of one language, shared by all its
  voices. Today's catalog has 22 voices in 7 languages.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With samples in place, an editor hears any voice with one press,
  using only a keyboard, in both themes.
- **SC-002**: In every tested order of play, stop, filter, section change and
  leaving, at most one sample plays and none plays after leaving.
- **SC-003**: With no samples in place, every card says "Sample unavailable" as
  required and an editor can still choose and publish a voice.
- **SC-004**: Every request for a sample without the editor role is refused.
- **SC-005**: Every clip in the app is at most 8 seconds long and was listened
  to by a person.

## Assumptions

- Only the Console v2 Channels page gets the button. The legacy Settings page
  has no voice cards and stays unchanged.
- The image in #152 shows the look to match. Its names, counts and descriptions
  are examples; the catalog decides what the cards say.
- Samples play at the volume of the device; there is no volume, seek or speed
  control.
- Playing a sample isn't audited, because it holds no personal data.
- Automated tests make no model call.
- Out of scope: the voice cards themselves (#137), samples in the Test Lab
  (#142), caller audio, creating samples while someone waits, and new storage,
  jobs, infrastructure or endpoints of the conversation runtime.
