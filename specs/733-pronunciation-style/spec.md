# Feature Specification: Pronunciation list and speaking style of the brand

**Feature Branch**: `copilot/feature-console-v2-pronunciation-list`

**Issue**: #733

**Created**: 2027-01-02

**Status**: Draft

**Input**: [Console v2 · Pronunciation list and speaking style of the brand](https://github.com/PerfectThymeTech/allegro/issues/733): an editor keeps one pronunciation list and one description of how the brand speaks, and the voice uses both in every call.

**Observed**: The voice says names of companies and products wrong, and it sounds the same for every brand. An editor would have to explain both in the prompt of every agent, which the speaking voice never gets to see.

**Expected**: On Channels, an editor writes down once how names are said and how the brand speaks. Both are added to the instructions of the voice automatically. Without them, the instructions stay exactly as they are today.

```sdd-scope
{
  "repair": false,
  "expected": "An editor keeps one pronunciation list and one speaking style on Channels, and the voice follows both in every call without a change to any agent",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get two new settings, and callers hear the result"},
    "intentChanged": {"value": "yes", "fact": "The issue adds a new outcome: names and style of the brand become settings of their own"},
    "interaction": {"value": "yes", "fact": "Channels gets two new cards in its voice section"},
    "interface": {"value": "yes", "fact": "The published settings get optional fields, and the instructions sent to the voice model get more text"},
    "data": {"value": "yes", "fact": "The list and the style are stored with each version"},
    "access": {"value": "no", "fact": "The same editors change the settings of Channels as today"},
    "security": {"value": "no", "fact": "Sign-in, signing and the network stay the same, and the existing check for secrets covers the new texts"},
    "privacy": {"value": "no", "fact": "Only names and a style written by editors are stored, nothing from a caller"},
    "breaking": {"value": "no", "fact": "Every new field is optional, and versions without them behave as today"},
    "destructive": {"value": "no", "fact": "No data is deleted or rewritten"},
    "irreversible": {"value": "no", "fact": "An editor removes the entries or the style and publishes again, or goes back to an earlier version"}
  }
}
```

Acceptance scenarios: User Story 1 covers the list and its use in a call, User Story 2 the style, User Story 3 the limits and refusals, and User Story 4 versions.

Visual decision: two cards below the choice of the voice on Channels. "Pronunciation" is a plain table with the fields "Word" and "Say it like", a language and **Remove** in each row, **Add a word** below it, and one line with the number of entries and how many fit, for example "12 of 50 words". "Speaking style" is one text field with a counter and the three examples as buttons below it.

Diagram decision: not required

## Clarifications

### Session 2027-01-02

Answers of @marvinbuss to `P733C1`, all in [this comment](https://github.com/PerfectThymeTech/allegro/pull/750#issuecomment-8305593447).

- Q: Which entries does the voice use when a caller changes the language during a call? → A: Q1, option A: those of the language in which the call starts and those without a language, for the whole call. (FR-003)
- Q: How many entries may the list have at most? → A: Q2, option A: 50, shown for example as "12 of 50 words". If a long voice text of the editor leaves less room, the page shows the smaller number. (FR-011, FR-012)
- Q: How does the page count the room, when letters need different amounts of it? → A: Q3: every entry counts with the room of a full one in Latin letters, so the number doesn't jump while someone types. An entry in letters that need more room, such as Japanese or Hindi, counts with what it really needs, so fewer than 50 can fit. The list of what the agents can do always keeps its full room. (FR-011, FR-012) (agent decision Q3)

The same comment confirms the three examples for the style (FR-005), the lengths of 40 and 60 characters (FR-001), the order after #723 (FR-015) and that the recordings with the new settings follow the merge (FR-018). It also sets a limit for the plan: at most about 400 new lines of product code without tests, named for each file.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Names are said right (Priority: P1)

An editor writes down once how "Allegro" or a product name is said, publishes, and every call says it that way.

**Why this priority**: A wrongly said company name is the first thing a caller notices.

**Independent Test**: Publish two made-up product names, start a call, and read the instructions sent to the voice. In `int`, listen to the recorded call.

**Acceptance Scenarios**:

1. **Given** the voice section of Channels, **When** the editor opens **Pronunciation**, **Then** they can add, change and remove entries with a word, how it is said in simple letters ("a-LEG-roh") and, if they want, a language.
2. **Given** published entries, **When** a call starts, **Then** the instructions of the voice contain them for the whole call: the greeting, the answers and after a handover.
3. **Given** published entries, **When** the editor opens any agent, **Then** its prompt is unchanged and doesn't show them.
4. **Given** entries for German, for English and without a language, **When** a call in German runs, **Then** only those for German and those without a language are used.
5. **Given** a text conversation, **When** it runs, **Then** everything sent to its models is the same as without the list and the style.

---

### User Story 2 - The voice sounds like the brand (Priority: P1)

An editor describes the style of the brand, for example "warm, calm, short sentences", and hears it in every call.

**Why this priority**: It is the second half of the outcome, and it needs no agent to change.

**Independent Test**: Publish a style that clearly differs from today's, and compare the recorded calls before and after.

**Acceptance Scenarios**:

1. **Given** the card **Speaking style**, **When** the editor writes up to 300 characters or chooses one of the three examples, **Then** it can be saved and published.
2. **Given** a published style, **When** a call runs in any language, **Then** the instructions of the voice contain it.
3. **Given** a style that says "never stop when the caller interrupts", **When** a caller interrupts, **Then** the voice still stops, because its rules come before the style.

---

### User Story 3 - What can't be saved (Priority: P2)

An editor sees how much room is left and learns in one sentence why something is refused.

**Why this priority**: Without it, a list that is too long would stop calls.

**Independent Test**: Fill the list to its limit and try one more entry, then try one case for each refusal.

**Acceptance Scenarios**:

1. **Given** some entries, **When** the editor looks at the card, **Then** it says how many it has and how many fit, for example "12 of 50 words".
2. **Given** a full list, **When** the editor tries to add one more, **Then** it can't be saved, and one sentence says why.
3. **Given** an entry or a style with a secret, or one that is too long, **When** the editor saves, **Then** nothing is saved, and one sentence says why without repeating the secret.

---

### User Story 4 - Part of every version (Priority: P2)

Both settings go through draft, comparison, publish and going back like all other settings of Channels.

**Why this priority**: An editor must be able to check a change and undo it.

**Independent Test**: Publish a list and a style, change both in a draft, compare, publish, and go back.

**Acceptance Scenarios**:

1. **Given** a changed list and style, **When** the editor opens the list of changes, **Then** it names each entry that was added, changed or removed, and the old and new style.
2. **Given** a published version with both, **When** the editor goes back to an earlier version, **Then** the list and the style of that version count again.
3. **Given** a version with both, **When** it is exported and imported, **Then** the file and the new draft contain them.
4. **Given** neither is set, **When** a call starts, **Then** the instructions of the voice are identical to today's.

### Edge Cases

- A caller changes from English to German: the entries of the English start go on, and those only for German aren't used.
- A word is listed once for German and once without a language: in a German call, the German entry counts.
- The same word is listed twice for the same language, or twice without one: it can't be saved. Capital letters don't make a difference.
- A row with only one of its two texts can't be saved. An empty row is ignored.
- An entry or a style contains a line break or text that looks like an instruction: line breaks are refused, and other text can't change the rules for the voice.
- The voice catalog no longer has the language of an entry: the entry stays, can be changed or removed, and blocks nothing.
- The editor's own instructions for the voice become longer, so the saved list no longer fits: the longer text can't be saved, and the sentence names the list.
- A test runs on a draft or an earlier version: the list and the style of that draft or version count.
- The settings change during a call: the call keeps what it started with.

## Requirements *(mandatory)*

### Functional Requirements

**List**

- **FR-001**: An editor MUST be able to add, change and remove entries under **Pronunciation** on Channels. An entry has the word as it is written (up to 40 characters), how it is said (up to 60 characters) and optionally one language from the list that Channels already offers.
- **FR-002**: A word MUST be listed at most once per language and once without a language. In a call, the entry for its language MUST win over the one without.
- **FR-003**: A call MUST use the entries for its language and those without a language, and no others. The language in which the call starts MUST count for the whole call, also when the caller changes it (Q1).

**Style**

- **FR-004**: An editor MUST be able to write one speaking style of up to 300 characters, or choose one of three examples. An example fills the field and can then be changed.
- **FR-005**: The examples MUST be: "Warm and calm, in short sentences.", "Friendly and lively, like a helpful colleague.", "Formal and precise, without small talk."
- **FR-006**: The style MUST decide the tone wherever the other instructions of the voice say something else about tone. It MUST NOT change their rules, such as waiting for an interruption, handing work to the agents and saying that it is an AI.

**Use in a call**

- **FR-007**: Both MUST be part of the instructions of the voice from the start of every voice call, so they count for the greeting, the answers and after a handover.
- **FR-008**: No prompt of an agent and no text that an editor wrote for the voice MUST change or show them.
- **FR-009**: Text conversations, and the voice with which a simulated caller speaks, MUST NOT change.
- **FR-010**: With neither set, the instructions of the voice MUST be identical to today's, byte by byte.

**Limits and refusals**

- **FR-011**: The list MUST have at most 50 entries (Q2). The page MUST show how many it has and how many fit, for example "12 of 50 words". If the other instructions of the voice leave less room, or entries use letters that need more room, such as Japanese or Hindi, it MUST show the smaller number. Every other entry MUST count as a full one, whatever its length (Q3). One entry more than fits MUST NOT be saved.
- **FR-012**: The list and the style MUST NOT shorten any other part of the instructions of the voice, and a call MUST NOT fail because of them.
- **FR-013**: The server MUST refuse an entry or a style that is too long, has a line break or contains a secret. One sentence MUST say why and MUST NOT repeat the secret.

**Versions**

- **FR-014**: Both MUST be part of the draft, the list of changes, publish, going back and, once #720 is in, the export and import of a version.
- **FR-015**: Versions without them MUST keep their content and behavior. The feature takes the version of the configuration contract after the one of #723.

**Quality**

- **FR-016**: The new cards MUST work with the keyboard and a screen reader and meet WCAG 2.2 AA.
- **FR-017**: The documents MUST describe both settings, their limits and the order in which the applications are updated.
- **FR-018**: In `int`, one call in English and one in German with two made-up product names MUST be recorded before and after.
- **FR-019**: The research MUST say whether Azure offers a voice of its own for a brand.

### Key Entities

- **Entry**: a word, how it is said, and optionally a language.
- **Speaking style**: one short text about how the brand speaks, for all languages.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In the recorded calls in `int`, both made-up names are said as written down, in English and in German, in the greeting and in an answer.
- **SC-002**: Every version without the two settings sends the same instructions to the voice as before.
- **SC-003**: With a full list and a style of 300 characters, every call starts, and no other instruction is missing or shortened.
- **SC-004**: An editor adds a name and publishes it without opening an agent.

## Out of Scope

- A voice of its own for the brand.
- Help for writing names correctly in transcripts.
- The sound of the speech model for datasets.
- Detecting the language that a caller speaks.
- Playing an entry on the page to hear it.

## Assumptions

- The language of a call is the one it starts in: the language named at the start, otherwise "Expected language" on Channels, otherwise English. Nothing detects a change of language today.
- The speaking voice stays the same for the whole call and never gets the prompts of agents. One place therefore covers the greeting, the answers and handovers.
- The style changes how the voice speaks, not the texts that agents write for it.
- The older Settings page doesn't get the new cards. It keeps both settings unchanged when it saves.
- The recordings in `int` need a deployment, so those with the new settings follow the merge.
- The plan needs at most about 400 new lines of product code, without tests. It names them for each file, and if it needs more, it says what could be left out.
