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

## Clarifications

### Session 2026-12-26

[Reply to C152-1](https://github.com/PerfectThymeTech/allegro/pull/362#issuecomment-8086688221),
decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
to apply the recommended options. These aren't personal decisions of @marvinbuss.

- Q1: Is this the right layout for the play button on a voice card? → A: As in
  the image: a round play button at the left, which turns into Stop in the same
  place. Pressing elsewhere on the card selects the voice. "Sample unavailable"
  is text under the description. (FR-001, FR-002, FR-004)
- Q2: Does this change need a new diagram? → A: No. (FR-010)
- Q3: When should a card say "Sample unavailable" for a voice without a clip?
  → A: As soon as the page opens, with the play button disabled. A clip that
  fails to play shows the text after the press. (FR-004)
- Q4: Which sentence should every voice say, in its own language? → A: "Hello,
  and thank you for calling; how can I help you today?" The plan lists the
  translations. (FR-007)
- Q5: How should the clips be added? → A: This pull request merges without
  clips. A follow-up issue for running the script, listening and adding the
  clips is opened when it merges. (FR-009)
- Q: The voice model holds a conversation, so how does it know that it should
  read the sentence? → A: The script sends one fixed instruction of its own to
  read the sentence word for word. It holds nothing from Allegro's settings.
  (agent decision Q6)
- Q: Can an editor try again after a sample failed to play? → A: Yes. The play
  button of that card stays usable. (agent decision Q7)

Visual decision: Q1 A, round play or stop button at the left of the card, then the name, the description and any "Sample unavailable" text, then the check mark of the selected voice.

Diagram decision: not required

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
4. **Given** a voice without a sample, **when** the page opens, **then** its
   card says "Sample unavailable" and its play button is disabled. **Given** a
   sample that can't be played, **when** the editor presses play, **then** the
   card says the same. In both cases choosing voices, editing and publishing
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
- A sample fails to play, for example because the network is down: the button
  stays usable, so the editor can try again.
- The session ends while the page is open: the sample is refused and the card
  says "Sample unavailable"; the app handles the sign-in as it does today.
- The conversation service is unreachable: the page shows no voice cards, as
  today, so it offers no samples.
- The voice model says something other than the sentence: the listening
  maintainer rejects the clip before it is added.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Each voice card on the Console v2 Channels page MUST have a round
  play button at its left that is separate from choosing the voice. Pressing
  anywhere else on the card MUST choose the voice. Playing or stopping MUST NOT
  change the selected voice, the unpublished changes or the publishing state.
- **FR-002**: While a sample plays, its button MUST be a Stop button in the
  same place. When the sample ends or is stopped, the button MUST become Play
  again.
- **FR-003**: At most one sample MUST play at a time. A sample MUST stop when
  another starts, when its card is no longer shown and when the editor leaves
  the page. Nothing MUST play without a press.
- **FR-004**: A card whose voice has no sample MUST say "Sample unavailable"
  under its description as soon as the page opens, with its play button
  disabled. A card whose sample can't be played MUST say so after the press.
  Everything else on the page MUST keep working.
- **FR-005**: Samples MUST be available only to signed-in users with the editor
  role, checked by the server for each request. Everyone else is refused. A
  request for an unknown voice is refused without looking for a file.
- **FR-006**: The button MUST work by keyboard and touch, name its voice and its
  action for assistive technology, and meet the existing contrast rules in both
  themes. "Sample unavailable" MUST be text, not colour alone.
- **FR-007**: A script MUST create one clip per voice of the catalog with the
  Azure voice deployment that Allegro already uses. A clip is at most 8 seconds
  long and holds one fixed sentence, the same for every voice of a language:
  "Hello, and thank you for calling; how can I help you today?", translated into
  that language. Besides the sentence, the script sends only its own fixed
  instruction to read it aloud. It MUST NOT send a prompt, caller text or
  setting from Allegro.
- **FR-008**: The script MUST name each voice whose clip failed or is too long,
  and MUST keep that voice's earlier clip. A person MUST listen to every clip
  before it is added to the app.
- **FR-009**: The page and the script MUST ship and work without the clips.
  Creating, hearing and adding the clips is a follow-up issue, opened when this
  feature merges.
- **FR-010**: The user guide MUST describe the button and "Sample unavailable".
  The steps for creating the clips MUST be documented as text, without a new
  diagram.

### Replaced rules

- `specs/137-channels-page` FR-002 says that the play icon of a voice card is
  decorative and not announced as a control. FR-001, FR-002 and FR-006 above
  replace that sentence. Every other rule of #137 stays.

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
- **SC-003**: With no samples in place, every card says "Sample unavailable"
  when the page opens and an editor can still choose and publish a voice.
- **SC-004**: Every request for a sample without the editor role is refused.
- **SC-005**: The script never saves a clip longer than 8 seconds, and its
  instructions require a person to hear every clip before it is added.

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
