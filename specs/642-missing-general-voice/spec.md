# Feature Specification: Settings stay usable when the chosen voice is no longer offered

**Feature Branch**: `copilot/fix-settings-voice-bug`

**Issue**: #642

**Created**: 2026-12-30

**Status**: Draft

**Input**: [Settings can't be opened once a chosen voice is no longer offered](https://github.com/PerfectThymeTech/allegro/issues/642), found while #606 was built (#634).

**Restores**: [FR-025 of specs/005-management-frontend-redesign](../005-management-frontend-redesign/spec.md): the settings are shown with their current values, and editors can change the voice. For the saved draft, [FR-004 of specs/606-voice-per-language](../606-voice-per-language/spec.md): the voices for single languages are saved and published together with the other settings.

**Observed**: Once an update removes the published voice from the voice list, the published settings can't be read. Studio, Channels and Test Lab show nothing, so no other voice can be published. Calls fail too: the runtime refuses the whole published version instead of using the default voice. Separately, after a restart of the console, a saved draft with a new voice for a language can't be opened until another page has read the status of the runtime.

**Expected**: The settings open, Channels names the missing voice, and the editor chooses another one. Calls go on with the default voice. A saved draft opens after a restart whichever page is opened first.

```sdd-scope
{
  "repair": true,
  "expected": "With a published voice that is no longer offered, the settings open, Channels names the voice and lets the editor choose another one, and calls start with the default voice",
  "source": {
    "kind": "spec",
    "revision": "commit:d9687990f3b1a0e641c03fb837661c08a6f18bf1",
    "reference": "specs/606-voice-per-language/spec.md#FR-004",
    "authority": "Approved for feature 606 and broken by the draft that does not open after a restart. The fault of the general voice breaks FR-025 of feature 005, which predates the gate ledger and has no recorded approval to cite"
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors see the settings and a notice again, and callers hear the default voice"},
    "intentChanged": {"value": "yes", "fact": "The spec of feature 606 left a missing general voice as it was; issue 642 replaces that"},
    "interaction": {"value": "yes", "fact": "Channels gets a notice that names the missing voice"},
    "interface": {"value": "yes", "fact": "The runtime and the console accept a published version that both refuse today; no field is added or changed"},
    "data": {"value": "no", "fact": "Nothing new is stored, and the missing voice stays in the published version until an editor changes it"},
    "access": {"value": "no", "fact": "The same people read and change the settings"},
    "security": {"value": "no", "fact": "Sign-in and signing stay the same, a new voice is still checked against the list, and a missing voice is never sent to the voice model"},
    "privacy": {"value": "no", "fact": "Only the id of a voice is shown, to people who see the settings today"},
    "breaking": {"value": "no", "fact": "Versions whose voice is offered behave as today"},
    "destructive": {"value": "no", "fact": "No data is deleted or rewritten"},
    "irreversible": {"value": "no", "fact": "The change can be reverted, and no stored data depends on it"}
  }
}
```

Acceptance scenarios: User Story 1 covers the settings, User Story 2 the start of a call, and User Story 3 a saved draft after a restart.

Visual decision: On Channels, a notice stands directly above the voice cards, where the chosen voice would be looked for. It names the missing voice first, then the voice that calls use instead, then what to do. No card is shown as chosen until the editor chooses one. It looks like the notice for a missing voice of a language.

Diagram decision: not required

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Open the settings and choose another voice (Priority: P1)

An update removed the published voice. An editor opens Channels, reads which voice is missing, chooses another one and publishes.

**Why this priority**: Today the editor can't repair the workflow at all.

**Independent Test**: Publish a voice, take it out of the voice list, open Channels, choose another voice and publish.

**Acceptance Scenarios**:

1. **Given** a published voice that is no longer offered, **When** somebody opens Studio, Channels or Test Lab, **Then** the page shows the published settings as before.
2. **Given** the same, **When** an editor opens Channels, **Then** a notice names the missing voice and the voice that calls use instead.
3. **Given** that notice, **When** the editor chooses an offered voice and publishes, **Then** the new version has that voice, and the notice is gone.
4. **Given** the same missing voice, **When** the editor publishes another change without choosing a voice, **Then** publishing works, and the missing voice and its notice stay.
5. **Given** any workflow, **When** somebody publishes a voice that isn't offered and isn't the published one, **Then** publishing is refused, as today.

---

### User Story 2 - Calls go on with the default voice (Priority: P1)

A caller calls after the update and hears the default voice.

**Why this priority**: A missing voice must not stop calls.

**Independent Test**: Publish a voice, take it out of the voice list, restart the runtime and start a call and a text conversation.

**Acceptance Scenarios**:

1. **Given** a published voice that is no longer offered, **When** a call starts, **Then** it uses the default voice, and the conversation shows that voice.
2. **Given** the same, and a voice for the expected language that is still offered, **When** a call starts, **Then** it uses the voice of the language.
3. **Given** the same, **When** a text conversation starts, **Then** it works as before.
4. **Given** a published voice that is offered, **When** a call starts, **Then** it starts exactly as today.

---

### User Story 3 - A saved draft opens after a restart (Priority: P2)

An editor saved a new voice for a language. The console restarts, and the editor opens Channels first.

**Why this priority**: Opening another page first works around it, but nobody can know that.

**Independent Test**: Save a draft with a new voice for a language, restart the console and open Channels before any other page.

**Acceptance Scenarios**:

1. **Given** a saved draft with a new offered voice, general or for a language, **When** the console has restarted and Channels is the first page opened, **Then** the draft opens with that voice.
2. **Given** the same, **When** Studio or Test Lab is the first page opened, **Then** it shows the draft too.

### Edge Cases

- The voice for a language and the general voice are both missing: calls use the default voice, and both notices name the default voice as the one used instead.
- A saved draft has a new voice that was never published, and that voice is no longer offered: [NEEDS CLARIFICATION: open the draft and name the voice, or keep refusing it?]
- The voice list can't be read: Channels shows the published settings read-only, as today, and doesn't call any voice missing.
- A voice comes back to the list: calls use it again, and the notice disappears, without publishing.
- A test runs on the published version or on an earlier one whose voice is missing: it uses the default voice, like a call. A voice that the tester picks still wins.
- Somebody loads an earlier version as a draft, and its missing voice isn't the published one: this stays refused, as today.

## Requirements *(mandatory)*

### Functional Requirements

**Settings**

- **FR-001**: Published settings MUST stay readable on every page when their voice is no longer offered.
- **FR-002**: Channels MUST name a published voice that is no longer offered, say which voice calls use instead, and let the editor choose an offered voice.
- **FR-003**: A missing voice that is already published MUST NOT block publishing other changes, and publishing them MUST NOT change it.
- **FR-004**: A voice that isn't offered and isn't the published one MUST be refused on publishing.
- **FR-005**: Wherever the console names the voice that calls use, it MUST name the default voice while the published one is missing.
- **FR-006**: The notice MUST be readable with a screen reader and meet WCAG 2.2 AA.

**Calls**

- **FR-007**: When the published voice is no longer offered, the runtime MUST still accept the published version, and calls MUST start with the default voice, unless a tester's pick or an offered voice for the language applies. [NEEDS CLARIFICATION: the issue assumes that the runtime does this already, but it doesn't; is changing it part of this bug?]
- **FR-008**: A missing voice MUST NOT affect text conversations.
- **FR-009**: The start of a call with an offered voice MUST be identical to today's.

**Saved drafts after a restart**

- **FR-010**: A saved draft with an offered voice MUST open after a restart of the console, whichever page is opened first.

**Documents**

- **FR-011**: The configuration guide MUST describe what happens with a missing general voice.

### Key Entities

- **General voice**: the voice on Channels that is used unless a language has its own. Feature 606 calls it the voice used otherwise.
- **Default voice**: the voice that the environment uses when a workflow has none.
- **Voice list**: the voices that the installed version offers. An update can change it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With a missing published voice, 100% of the pages that show settings today show them.
- **SC-002**: An editor can replace the missing voice on Channels alone, without another tool.
- **SC-003**: With a missing published voice, every call and every text conversation starts.
- **SC-004**: For every version whose voice is offered, the start of a call is identical to today's.
- **SC-005**: After a restart, a saved draft with an offered voice opens at the first attempt on every page.

## Out of Scope

- Removing or adding voices in the list.
- Replacing a missing voice automatically in the published version.
- Loading an earlier version whose voice is missing.
- A default voice that is itself not offered. That is a fault of the environment's configuration.

## Assumptions

- The console and the runtime are updated together, so both lose the voice at the same time.
- The missing voice is named by its id, because its display name leaves with the list. Voices of single languages are named the same way.
- The behavior for voices of single languages (feature 606) stays, apart from the opening of drafts.
