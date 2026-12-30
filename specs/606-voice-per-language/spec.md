# Feature Specification: A fitting voice for each language

**Feature Branch**: `copilot/feature-fitting-voice-for-each-language`

**Issue**: #606

**Created**: 2026-12-30

**Status**: Draft

**Input**: [A fitting voice for each language](https://github.com/PerfectThymeTech/allegro/issues/606), step 3 of the plan in #596: an editor can choose a voice for single languages, and a call starts with the voice of the language that is expected.

**Observed**: A workflow has one voice for every language. A voice made for English has an audible accent in German. No setting says which language a call is expected in: the shipped texts always say "Start in English".

**Expected**: On Channels, an editor chooses a voice for single languages, next to the voice that is used otherwise. A call starts with the voice of its expected language and keeps it. Without any choice everything stays as it is today.

```sdd-scope
{
  "repair": false,
  "expected": "An editor can choose a voice for single languages, a call starts with the voice of its expected language and keeps it, and the conversation shows which voice spoke",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get new settings, and callers can hear another voice"},
    "intentChanged": {"value": "yes", "fact": "Today one voice speaks every language, on purpose; the issue replaces that rule"},
    "interaction": {"value": "yes", "fact": "Channels gets voices for single languages, and Test Lab, simulated callers and the conversation change too"},
    "interface": {"value": "yes", "fact": "Published settings, the start of a test call and the conversation record get optional fields"},
    "data": {"value": "yes", "fact": "The voices for single languages are stored with the workflow, and the voice that spoke with the conversation"},
    "access": {"value": "no", "fact": "The same editors change the settings, and the same people see conversations"},
    "security": {"value": "no", "fact": "Sign-in, signing and the network stay the same; the new values are checked against the voice catalog"},
    "privacy": {"value": "no", "fact": "Only the name of a catalog voice is stored, nothing that the caller said and no language detected from the caller"},
    "breaking": {"value": "no", "fact": "Every new field is optional, and published versions without them behave as today"},
    "destructive": {"value": "no", "fact": "No data is deleted or rewritten"},
    "irreversible": {"value": "no", "fact": "An editor removes the choice and publishes again"}
  }
}
```

Acceptance scenarios: User Story 1 covers the choice on Channels, User Story 2 the start of a call, User Story 3 tests and the conversation, and User Story 4 a voice that is no longer offered.

Visual decision: On Channels, the cards for the voice that is used otherwise stay first. Below them, a list "Voices for single languages" has one row per language: the language, its chosen voice or "Same as otherwise", and the play button. A notice about a voice that is no longer offered stands in its row.

Diagram decision: not required

## Clarifications

Clarify round 1 is open in [questions.md](questions.md). Requirements marked *proposed* follow the recommendation there until a person answers.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Choose a voice for a language (Priority: P1)

An editor opens Channels, listens to the German voices, chooses one for German and publishes. The voice that is used otherwise stays.

**Why this priority**: Without the choice, nothing else here has an effect.

**Independent Test**: Choose a German voice, publish, reload the page and compare the published settings.

**Acceptance Scenarios**:

1. **Given** a workflow without voices for single languages, **When** the editor opens Channels, **Then** today's voice is shown as the one used otherwise, and every language says "Same as otherwise".
2. **Given** the row for German, **When** the editor plays a voice there, **Then** its sample is heard in German, and nothing is chosen by that.
3. **Given** a chosen German voice, **When** the editor publishes, **Then** the new version has this voice for German, and all its other settings are unchanged.
4. **Given** a published German voice, **When** the editor sets German back to "Same as otherwise" and publishes, **Then** the workflow is again as it was without the choice.

---

### User Story 2 - The call starts with the fitting voice (Priority: P1)

A caller who is expected to speak German hears a German voice from the first word.

**Why this priority**: This is the outcome that the issue asks for.

**Independent Test**: With a German voice chosen, start one call expected in German and one in English, and compare the voice that is requested.

**Acceptance Scenarios**:

1. **Given** no voice for a single language and no expected language, **When** a call starts, **Then** the request to the voice model is identical to today's.
2. **Given** a German voice, **When** a call expected in German starts, **Then** it uses that voice.
3. **Given** a German voice, **When** a call expected in English starts, **Then** it uses the voice for English or, without one, the voice used otherwise.
4. **Given** a call that started with the German voice, **When** the caller changes to English, **Then** the same voice goes on in English.
5. **Given** a call expected in German and the shipped voice text, **When** the call starts, **Then** the voice greets in German (*proposed*, Q2).

---

### User Story 3 - The same rule in tests, visible afterwards (Priority: P2)

A tester runs a German call in Test Lab or with a simulated caller, and sees afterwards which voice spoke.

**Why this priority**: It lets the team check the choice before callers hear it.

**Independent Test**: Run one test per way with a German voice, and read the voice in each conversation.

**Acceptance Scenarios**:

1. **Given** a German voice, **When** a tester starts a voice test expected in German, **Then** it uses that voice.
2. **Given** a tester who picked a voice for the test, **When** the test starts, **Then** the picked voice wins, as today.
3. **Given** a German voice and a simulated caller that is expected to speak German, **When** it calls, **Then** Allegro answers with that voice.
4. **Given** a voice conversation, **When** someone who may see it opens it, **Then** it shows the voice that spoke for Allegro.
5. **Given** a text conversation, or a voice conversation from before this change, **When** it is opened, **Then** it shows no voice, and nothing is guessed.

---

### User Story 4 - A chosen voice is no longer offered (Priority: P2)

The German voice disappears from the catalog. Calls go on, and the editor learns about it.

**Why this priority**: A missing voice must not stop calls.

**Independent Test**: Publish a German voice, take it out of the catalog, start a call expected in German and open Channels.

**Acceptance Scenarios**:

1. **Given** a published German voice that is no longer offered, **When** a call expected in German starts, **Then** it uses the voice that is used otherwise, and the conversation shows that voice.
2. **Given** the same workflow, **When** the editor opens Channels, **Then** the row for German names the missing voice and says that calls use the voice used otherwise.
3. **Given** the same workflow, **When** the editor publishes another change, **Then** the missing voice doesn't block it.

### Edge Cases

- The voice that is used otherwise is itself no longer offered: this stays as today.
- An expected language has no voice of its own: the voice used otherwise speaks, also when that voice was made for another language.
- The catalog can't be read: Channels keeps the choices and says so, and none of them is lost by publishing.
- A test runs on an earlier version or on a draft: the voices of that version or draft count.
- Two languages have the same voice, or a language has the same voice as the one used otherwise: this follows Q4.
- The settings change during a call: the call keeps the voice it started with.
- A simulated caller speaks with a voice of its own: it still differs from the voice that answers.

## Requirements *(mandatory)*

### Functional Requirements

**Choice on Channels**

- **FR-001**: An editor MUST be able to choose, change and remove a voice for each language of the voice catalog, next to the voice that is used otherwise.
- **FR-002**: The voices offered for a language MUST be those that the catalog lists for it (*proposed*, Q4).
- **FR-003**: Each voice offered for a language MUST be playable in that language, with the play button that Channels has today.
- **FR-004**: The choices MUST be saved, compared, published and restored together with the other settings of Channels.
- **FR-005**: The new controls MUST work with the keyboard and a screen reader and meet WCAG 2.2 AA.

**Start of a call**

- **FR-006**: The workflow MUST have an expected language that an editor can set, with English as the default (*proposed*, Q1).
- **FR-007**: A call MUST start with the voice chosen for its expected language. Without one, it MUST start with the voice used otherwise.
- **FR-008**: The voice MUST NOT change during a call, also when the language does.
- **FR-009**: With the shipped voice text, the call MUST greet in the expected language. A workflow's own voice text MUST be sent unchanged (*proposed*, Q2).
- **FR-010**: Without a voice for a single language and without an expected language, the start of a call MUST be identical to today's.

**Tests**

- **FR-011**: A tester MUST be able to choose the expected language of a voice test in Test Lab for that test only (*proposed*, Q1). A voice that the tester picks MUST win over the rule, as today.
- **FR-012**: A simulated caller MUST be able to have a language that decides the expected language of its calls. Without one, the calls use that of the workflow (*proposed*, Q3).
- **FR-013**: Every voice conversation MUST store the voice that spoke for Allegro and show it where the conversation's details are shown. Conversations without this information MUST stay readable and show none.

**A voice that is no longer offered**

- **FR-014**: If the voice for a language is no longer offered, a call MUST start with the voice used otherwise and MUST NOT fail because of it.
- **FR-015**: Channels MUST name the missing voice and its language and say which voice is used instead. The missing voice MUST NOT block publishing.
- **FR-016**: A newly chosen voice that the catalog doesn't offer MUST be refused, as today.

**Documents and checks**

- **FR-017**: The documents MUST describe the choice, the rule, the fallback and the order in which the applications are updated.
- **FR-018**: Changed instructions for the voice MUST be checked by an evaluation or a described test in Test Lab before release (constitution, Principle XVIII).

### Key Entities

- **Voice used otherwise**: today's voice of the workflow.
- **Voice for a language**: a language of the catalog and the voice chosen for it. At most one per language.
- **Expected language**: the language in which a call is expected to start. It is known before the call and never detected from the caller.
- **Voice that spoke**: the voice that a voice conversation started with, kept with the conversation.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For every published version without the new choices, the start of a call is identical to today's.
- **SC-002**: With a German voice, every call expected in German starts with it, and no call expected in English does.
- **SC-003**: Every new voice conversation shows the voice that spoke.
- **SC-004**: With a chosen voice that is no longer offered, every call still starts, and Channels names the voice.

## Out of Scope

- A voice of its own for the brand.
- Changing the voice during a call.
- New languages, and new voices in the catalog.
- Detecting the language before the first word.
- Telephone lines. They aren't connected yet, and can name the expected language of a call later.
- The language in which text conversations start.
- The voice with which a simulated caller itself speaks.

## Assumptions

- The languages are those of today's catalog: English, Portuguese, German, French, Hindi, Japanese and Korean.
- Voice calls today come only from Test Lab and simulated callers, because telephony isn't connected.
- The repository contains no recorded voice samples yet, so every play button says "Sample unavailable". A maintainer with access to the voice deployment creates them with the existing script; its greeting for each voice is in the voice's own language. This feature doesn't need new samples as long as FR-002 holds.
- The runtime refuses settings that it doesn't know. The plan therefore decides the order in which the applications are updated.
