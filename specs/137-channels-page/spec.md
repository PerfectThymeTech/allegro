# Feature Specification: Console v2 Channels page

**Feature Branch**: `marvinbuss-console-v2-channels-page`

**Issue**: #137 · Parent #176

**Created**: 2026-12-25

**Status**: Draft

**Input**: Replace the Channels page content in the Console v2 shell with
sections for Voice, Text, Telephony, Handovers and Service. Keep the legacy
Settings page unchanged.

Today all settings sit in one long column and voices hide in a drop-down.
Expected: an editor finds settings by section, picks a voice from cards,
sees what differs from live and publishes as before.

```sdd-scope
{
  "repair": false,
  "expected": "In the v2 shell an editor finds each channel setting in a named section, compares voices as cards and publishes through the existing action.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors see a new page layout in the v2 shell."},
    "intentChanged": {"value": "yes", "fact": "Issue #137 asks for sections, voice cards, a slider and change marks that no approved spec describes."},
    "interaction": {"value": "yes", "fact": "The section menu, language filter, voice cards, slider and switches replace a single form."},
    "interface": {"value": "no", "fact": "The page uses the existing configuration and status calls unchanged."},
    "data": {"value": "no", "fact": "The same conversation settings are read and published; nothing new is stored."},
    "access": {"value": "no", "fact": "The Channels page already requires the editor role and server checks stay as they are."},
    "security": {"value": "no", "fact": "No new endpoint, credential or trust boundary."},
    "privacy": {"value": "no", "fact": "No new data is shown, sent or logged; prompt text stays out of logs."},
    "breaking": {"value": "no", "fact": "The v2 shell is off by default and the legacy page and its routes stay unchanged."},
    "destructive": {"value": "no", "fact": "Publishing adds a revision as it does today."},
    "irreversible": {"value": "no", "fact": "An earlier value can be published again, and the shell selection can be reverted."}
  }
}
```

Acceptance scenarios: US1 1-4 and US2 1-3 below are new cases.

## Clarifications

### Session 2026-12-25

[Reply to C137-1](https://github.com/PerfectThymeTech/allegro/pull/320#issuecomment-8075331089), applying @marvinbuss's standing delegation to take the
recommended options.

- Q1: Is this the right page structure? → A: menu, settings, explainer (Voice
  only), publishing in the page header.
- Q2: Does this change need a new diagram? → A: not required.

Visual decision: Q1 A, section menu, then settings cards, then the Voice explainer, with publishing in the page header; stacked in that order below 1180 px.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Set up how the voice channel sounds and behaves (Priority: P1)

An editor compares voices, adjusts timing and instructions, understands how a
voice turn is built and publishes.

**Why this priority**: Voice has the most settings and is the hardest part of
today's page to use.

**Independent Test**: Choose a filtered voice and a new idle timeout by
keyboard, publish, and check the published settings.

1. **Given** a reachable service, **when** the editor opens Channels, **then**
   Voice is selected and shows the catalog as cards with the number of voices
   and languages, the default voice marked and the current one selected.
2. **Given** the cards, **when** the editor picks a language, **then** only
   that language's voices show and the selected voice does not change.
3. **Given** a changed voice or timeout, **when** it differs from live, **then**
   the setting and its section are marked until it is published or changed back.
4. **Given** changed instructions or platform rules, **when** the editor
   publishes, **then** today's confirmation appears first.

### User Story 2 - Change text, handover and service settings (Priority: P1)

An editor finds every other setting that is editable today and publishes
changes from several sections together.

**Why this priority**: The v2 page replaces the old one, so nothing may be lost.

**Independent Test**: Change a text limit and the handover announcement,
publish once, and check both.

1. **Given** changes in two sections, **when** the editor switches sections and
   publishes, **then** both are kept and published in one revision.
2. **Given** an invalid value in a section that is not open, **when** the editor
   publishes, **then** nothing is published and that section opens with its error.
3. **Given** an unreachable conversation service, **when** the page opens,
   **then** it explains why, shows the known values and allows no edits.

### Edge Cases

- A voice without an accent or a presentation shows only what is known.
- A stored voice that is no longer in the catalog stays named, no card is
  selected, and publishing asks for a voice from the list, as today.
- Another manager publishes meanwhile: today's notice, conflict message and
  **Reload** appear in every section and keep the edits.
- With an unreachable service, defaults are unknown. Unstored values show as
  unknown rather than as a made-up number.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: In the v2 shell, `/channels` MUST show a section menu with Voice,
  Text, Telephony, Handovers and Service, starting at Voice. Sections switch
  within the page and keep unpublished edits. Telephony is visible but
  unavailable and says that it is planned. Access rules stay as they are. The
  legacy Settings page and its routes stay unchanged.
- **FR-002**: Voice MUST offer the catalog as single-choice cards showing the
  name, language and any accent and presentation, with a language filter, computed
  counts and a mark on the default voice. The play icon is decorative and not
  announced as a control.
- **FR-003**: Voice MUST also hold the idle timeout as a slider over today's
  range, the quiet update switch, the frontend model instructions, the voice
  platform rules, the voice global prompt and an explainer of what the frontend
  model and the backend agent receive in a voice turn, in order.
- **FR-004**: Text MUST hold the reply length limit, platform rules and global
  prompt; Handovers the announcement switch; Service today's read-only values.
  Every setting editable today MUST be editable exactly once, with today's
  limits, defaults, validation, byte counts and **Restore default**.
- **FR-005**: The page MUST mark each setting that differs from the live
  revision, and each section that contains one.
- **FR-006**: Publishing MUST use the existing action, confirmation, conflict
  handling and messages, and be reachable from every section. A refused value
  MUST open the first section with an error.
- **FR-007**: If the conversation service cannot be reached, the page MUST
  explain why and be read-only.
- **FR-008**: All controls MUST work by keyboard with clear names and states in
  both themes and meet the existing contrast rules. Below 1180 px the columns
  stack without horizontal scrolling.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor can choose a voice, change the idle timeout and publish
  using only the keyboard, in both themes.
- **SC-002**: All ten settings that are editable today can be changed and
  published from the v2 page, and the legacy page behaves as before.
- **SC-003**: In both themes every section passes the keyboard, name, state and
  contrast checks, and nothing scrolls sideways at 1180 px or 360 px.

## Assumptions

- The images in #137 show the layout and character to match, not measurements.
- "Live" means the active published revision the page was loaded from.
- Out of scope: voice samples (#152), service health and retiring Status (#153),
  drafts (#129), full review and publish (#166), a section address (#134),
  telephony itself, and activating or deploying the v2 shell.
