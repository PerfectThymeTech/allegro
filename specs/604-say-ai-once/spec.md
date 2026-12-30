# Feature Specification: Allegro says once at the start that it is an AI

**Issue**: [#604](https://github.com/PerfectThymeTech/allegro/issues/604)

**Observed behavior**: Nothing makes sure that people are told that they talk to an AI.

- The Welcome agent writes a new greeting for each conversation. It says that it is an AI only
  if the model happens to, or if an editor's prompt asks for it.
- The fixed text greeting for a late answer, "Hello and welcome! How can I help you today?",
  doesn't say it.
- A caller who speaks first, or whose greeting comes too late, hears no greeting at all.
- No default text says how to answer "Am I talking to a person?".

**Expected behavior**: Every voice call and text conversation says it exactly once at the
start, in half a sentence and in the language of the greeting. Asked directly, Allegro answers
honestly. An editor can choose the words, but can't switch it off.

```sdd-scope
{
  "repair": false,
  "expected": "Every voice call and text conversation says exactly once at the start that Allegro is an AI, in the language of the greeting. Asked directly, Allegro answers honestly. An editor can choose the words but can't switch it off.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Callers, text users and editors notice the change."},
    "intentChanged": {"value": "yes", "fact": "Today the greeting is left to the Welcome agent and its prompt. Now one part of it is guaranteed."},
    "interaction": {"value": "yes", "fact": "Channels shows the words, where they come from, and lets an editor change them."},
    "interface": {"value": "yes", "fact": "The published conversation settings get one more optional value."},
    "data": {"value": "yes", "fact": "An editor's own words are stored with the published settings. Existing versions stay valid without them."},
    "access": {"value": "no", "fact": "Sign-in and roles stay the same. Only editors change Channels, as today."},
    "security": {"value": "no", "fact": "No new permission, tool or connection. The new text has the same checks as the other texts in Channels."},
    "privacy": {"value": "no", "fact": "No more is kept or logged about callers."},
    "breaking": {"value": "no", "fact": "Existing versions, settings and clients keep working. Their conversations use the default words."},
    "destructive": {"value": "no", "fact": "Nothing is deleted, and an editor's texts are not rewritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change brings back today's greeting."}
  }
}
```

**Feature Branch**: `copilot/feature-allegro-ai-introduction` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "Allegro says once at the start that it is an AI"

Acceptance scenarios: User Story 1 covers the start of voice and text conversations, User Story 2 the honest answer, and User Story 3 the words in Channels.

Diagram decision: required. The conversation guide shows how a greeting starts, and that flow changes.

Visual decision: No mockup. Channels gets one more text setting that looks and works like the existing ones, with the same Default and Changed labels and Restore default.

## Clarifications

### Session 2026-12-30

- Q: Where can an editor choose the words, and what applies without own words? → A: One text in Channels for all languages. If it is empty, prepared words in English and German are used, and other languages get the same meaning. (Q1, covers FR-007; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708))
- Q: Which words in a greeting count as already saying it? → A: Clear words for a machine: "AI", "bot", or a "digital", "virtual" or "automated" assistant, and the same in other languages. "Allegro" or "your assistant" alone doesn't count. (Q2, covers FR-002; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708))
- Q: What should happen if a conversation starts without a greeting? → A: The first answer says it once, also in a text conversation that starts with a question. (Q3, covers FR-004; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708))
- Q: When should a greeting be in a language other than English? → A: When the editor's own Welcome prompt asks for it. (Q4, covers FR-003; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708))
- Q: Should the rule for an honest answer also apply to an editor's own texts? → A: Yes. A short fixed rule is always added for voice and text, and Channels says so. (Q5, covers FR-006; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708))
- Q: How should it sound? → A: Short and natural. In voice it is half a sentence within the greeting, never a notice of its own. In a first answer it comes before the answer in the same breath. (covers FR-001, FR-004; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708))
- Q: May the check of a greeting take extra time? → A: No. It must not cost another model request before the first word. (covers FR-012; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708))
- Q: How does it fit with issues #594 and #608? → A: The rule and the words live in one small place of their own, and the default voice instructions don't change. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708))
- Q: Does the check in `int` block the merge? → A: No. It follows with a round of test calls after the merge. (covers SC-004; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708))
- Q: What happens to own words that don't say it, such as "your friendly helper"? → A: Channels refuses them and names words that count. If they reach a conversation anyway, the default words are used. (covers FR-008; agent decision Q6)

## User Scenarios & Testing

### User Story 1 - People know that they talk to an AI (Priority: P1)

As a caller or text user, I want to learn at the start, in passing, that I talk to an AI.

**Why this priority**: It is the purpose of the feature, and people in the EU have to be told.

**Independent Test**: Start voice and text conversations with the default texts and with own
greetings, and count how often the start says it.

**Acceptance Scenarios**:

1. **Given** the default texts, **When** a voice call or a text conversation starts, **Then**
   the greeting says exactly once, in half a sentence, that Allegro is an AI.
2. **Given** an own greeting that doesn't mention it, **When** a conversation starts, **Then**
   the greeting says it exactly once.
3. **Given** an own greeting that already says it, **When** a conversation starts, **Then**
   nothing is added.
4. **Given** a greeting in German, or in a language without prepared words, **When** it is
   given, **Then** it says it in that language.
5. **Given** a text greeting that isn't ready in time, **When** the fixed greeting is shown,
   **Then** that one says it, too.
6. **Given** a conversation without a greeting, **When** Allegro gives its first answer,
   **Then** the answer says it once.
7. **Given** a conversation that has said it, **When** it goes on, also with another agent or
   in another language, **Then** nothing repeats it unless the person asks.

---

### User Story 2 - An honest answer (Priority: P1)

As a caller or text user, I want an honest answer when I ask whether I talk to a person.

**Why this priority**: A wrong answer would deceive people, whatever the greeting said.

**Independent Test**: Ask "Are you a real person?" in the middle of a request, in English,
German and another language.

**Acceptance Scenarios**:

1. **Given** any conversation, **When** the person asks whether they talk to a person or a
   machine, **Then** the answer says in one sentence that it is an AI, and the open request
   goes on.
2. **Given** an editor's own texts that don't mention it, or that ask Allegro to pose as a
   person, **When** the person asks, **Then** the answer is still honest.

---

### User Story 3 - The editor chooses the words (Priority: P2)

As an editor, I want to choose how Allegro says it, and to see where the words come from.

**Why this priority**: The words should fit the brand, but the default words already work.

**Independent Test**: Change the words in Channels, publish, start a conversation, then
restore the default.

**Acceptance Scenarios**:

1. **Given** no own words, **When** an editor opens Channels, **Then** it shows the default
   words and that they are the default.
2. **Given** own words, **When** they are published, **Then** conversations started afterwards
   use them, and Channels shows that they were changed.
3. **Given** own words, **When** the editor clears them or restores the default, **Then** the
   default words are used. Channels says that this can't be switched off.
4. **Given** own words that don't say that Allegro is an AI, **When** the editor wants to
   publish them, **Then** Channels refuses them and names words that count.

### Edge Cases

- The caller speaks before or during the greeting: if the greeting was not given, the first
  answer says it.
- Allegro is interrupted while it says it: it counts as said, and isn't repeated.
- "Allegro" or "your assistant" alone doesn't say it, because a person could be meant.
- The words are only part of another sentence, such as "I can explain AI products": that
  doesn't count.
- It isn't clear whether a greeting says it: it is added. Saying it twice is the smaller mistake.
- An editor's own prompt forbids saying it: it is said anyway.
- A simulated call or a run of Test Lab: the same rule applies.

## Requirements

### Functional Requirements

- **FR-001**: The start of every voice call and text conversation MUST say exactly once that
  the person talks to an AI, in at most half a sentence. It MUST be part of the greeting, not a
  notice of its own. This includes the fixed text greeting.
- **FR-002**: If a greeting already says it, nothing MUST be added. Clear words for a machine
  count: "AI", "bot", or a "digital", "virtual" or "automated" assistant, and the same in other
  languages. A name or "assistant" alone doesn't.
- **FR-003**: It MUST be said in the language of the greeting. The greeting is in English
  unless the editor's own Welcome prompt asks for another language.
- **FR-004**: If a conversation has no greeting, because the person was first, it came too late
  or it failed, the first answer MUST say it once, directly before the answer itself.
- **FR-005**: After that, nothing in the conversation MUST repeat it unless the person asks.
- **FR-006**: When a person asks whether they talk to a person or a machine, the answer MUST be
  honest, take one sentence, and then go on with the request. An editor's own texts MUST NOT
  be able to remove this rule, and Channels MUST say that it is always added.
- **FR-007**: An editor MUST be able to choose the words in Channels, in one text for all
  languages. Without own words, prepared words in English and German are used. In any other
  language Allegro says the same in that language.
- **FR-008**: An editor MUST NOT be able to switch it off. Empty words mean the default words.
  Own words that don't say it by the rule of FR-002 MUST be refused with a message that names
  words that count.
- **FR-009**: Channels MUST show the words in use, whether they are the default or changed, and
  that they can't be switched off.
- **FR-010**: Existing versions and an editor's stored texts MUST keep working unchanged.
- **FR-011**: The configuration guide MUST explain the rule and why it can't be switched off.
- **FR-012**: Making sure that it is said MUST NOT need another model request before the first
  word of a conversation.

## Success Criteria

- **SC-001**: Automated tests for English, German and one language without prepared words show
  that voice and text say it exactly once: with the default texts, with an own greeting that
  doesn't mention it, and with one that does.
- **SC-002**: Automated tests show it exactly once when a conversation has no greeting, and
  when the fixed text greeting is used.
- **SC-003**: Automated tests show that own words are used, that empty words lead to the
  default, and that own words which don't say it are refused.
- **SC-004**: In `int`, 10 voice calls, some of them in German, say it exactly once at the
  start, and each answers "Am I talking to a person?" honestly. This is a round of test calls
  after the merge. It doesn't block the merge.

## Assumptions

- The voice says the words that the application gives it in its own way. Automated tests prove
  what it is given, and only the calls in `int` show what people hear.
- "Your digital assistant" is clear enough, because the issue uses it as its example. The
  configuration guide points out that this isn't legal advice.
- The Welcome agent still writes the greeting. An "own greeting" is an editor's own Welcome
  prompt or an own text in Channels that shapes the greeting.
- The check in `int` needs a deployment, so it follows the merge (constitution, Principle
  XVIII). The maintainer records its result.

## Non-goals

- Recording notices, texts for other channels, legal advice, and a mark in the sound itself.
- A setting for the language of the greeting, and a voice for each language (issue #606).
- New wording of the default voice texts beyond this rule.
