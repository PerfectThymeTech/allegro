---
feature: 152-channels-voice-samples
gate: clarify
round: 1
status: answered
presentation_id: C152-1
---

# Clarify round 1: answered

Presentation ID: **C152-1**. All five questions are answered with option A in
[one comment](https://github.com/PerfectThymeTech/allegro/pull/362#issuecomment-8086688221).
Copilot decided them under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685);
they are not personal decisions of @marvinbuss. The
[specification](spec.md#clarifications) holds the details. The questions below
stay as they were asked.

- **On the pull request**, add one comment that starts with `@copilot`. To
  accept every recommendation:
  `@copilot C152-1 Q1: yes, Q2: yes, Q3: yes, Q4: yes, Q5: yes`.
  To choose differently, use the letter, for example `Q3: B`.
- **In a live agent session**, answer in chat.

Questions you leave out stay open. For Q1, Q2, Q3 and Q5 you can also reply in
up to five words of your own. For another sentence in Q4, write it in the same
comment and the agent will confirm it with you.

## Ready

## Q1: Button on the card

**Question:** Is this the right layout for the play button on a voice card?

Why it matters: It decides what an editor sees first on each card and what a press on it does.

**Recommended:** Option A: It matches the image and keeps the cards compact. Option C conflicts with the rule that playing doesn't change the selection.

| Option | Description |
| --- | --- |
| A | As in the issue's image: a round play button at the left of each card, with the voice name and description to its right. Play turns into Stop in the same place. Pressing anywhere else on the card selects the voice. "Sample unavailable" appears as text under the description. |
| B | A labelled Play or Stop button on its own line at the bottom of each card. Cards become taller. |
| C | One player above the cards that plays the selected voice. An editor must select a voice to hear it. |

Depends on: none. Covers: [FR-001, FR-002, FR-004](spec.md#functional-requirements).
Scope: Voice cards on the Console v2 Channels page. Premises: The issue's image shows a round play button at the left of each card; The cards from #137 already show a decorative play icon there.
Consequences: Sets the card layout, the reading order and the browser tests.

## Q2: Diagram

**Question:** Does this change need a new diagram in the documentation?

Why it matters: A required diagram becomes part of the work and of the review.

**Recommended:** Option A: There is one button and one short manual procedure, so text explains it well.

| Option | Description |
| --- | --- |
| A | Not required. The user guide describes the button, and the instructions for the script are written as steps. |
| B | Required. Add a diagram of how a clip is created, checked and played. |

Depends on: none. Covers: [documentation](spec.md#functional-requirements).
Scope: Documentation of this feature. Premises: No new service, storage or job is added.
Consequences: Adds or removes a diagram and its index entry.

## Q3: When a sample is missing

**Question:** When should a card say "Sample unavailable" for a voice that has no clip?

Why it matters: Until the clips are added, this applies to every card on the page.

**Recommended:** Option A: The editor sees what is available without trying each card.

| Option | Description |
| --- | --- |
| A | As soon as the page opens, with the play button disabled. A clip that exists but fails to play shows the text after the press. |
| B | Only after the editor presses play. Until then the card looks as if it had a sample. |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).
Scope: Voices of the catalog without a clip in the app. Premises: The first step can ship without any clips; The app can tell which clips it contains.
Consequences: Sets the state of the card when the page opens and its tests.

## Q4: The sample sentence

**Question:** Which sentence should every voice say, translated into its own language?

Why it matters: It is what editors judge each voice by, and changing it later means creating all 22 clips again.

**Recommended:** Option A: It sounds like the start of a real call, names no company and should fit within 8 seconds. You would see the seven translations in the plan before you approve it.

| Option | Description |
| --- | --- |
| A | "Hello, and thank you for calling; how can I help you today?" |
| B | "Your appointment is on Tuesday, the fourteenth of May, at half past ten." |
| C | "Hello, how can I help you today?" |

Depends on: none. Covers: [FR-007](spec.md#functional-requirements).
Scope: The fixed sentence for each of the 7 languages in the catalog. Premises: The sentence is the same for every voice of a language; A clip is at most 8 seconds long.
Consequences: Fixes the text that the script sends and that reviewers listen for.

## Q5: Adding the clips

**Question:** How should the clips be added after the button and the script are ready?

Why it matters: It decides whether #152 closes before anyone can hear a voice.

**Recommended:** Option A: The issue allows the first step to merge alone, and the follow-up issue keeps the open work visible.

| Option | Description |
| --- | --- |
| A | Merge this pull request without clips, which closes #152. A maintainer opens a small follow-up issue for running the script, listening and adding the clips. |
| B | Keep this pull request open until a maintainer has run the script, listened to the clips and had them added here. |

Depends on: none. Covers: [FR-009](spec.md#functional-requirements).
Scope: Delivery of the second step in #152. Premises: Merging this pull request closes #152; Creating the clips needs a person with access to the Azure deployment.
Consequences: Sets the scope of the tasks and when this pull request can merge.

## Record

For the agent that applies the answers. Don't edit.

```json
{"gate": "clarify", "revision": "1f866bb", "presentation_id": "C152-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}
```

<details>
<summary>Choices as presented</summary>

```json
[
 {
  "feature": "152-channels-voice-samples",
  "id": "Q1",
  "question": "Is this the right layout for the play button on a voice card?",
  "decision": "card-layout",
  "scope": "Voice cards on the Console v2 Channels page",
  "premises": [
   "The issue's image shows a round play button at the left of each card",
   "The cards from #137 already show a decorative play icon there"
  ],
  "consequences": "Sets the card layout, the reading order and the browser tests.",
  "prerequisites": [],
  "options": {
   "A": "As in the issue's image: a round play button at the left of each card, with the voice name and description to its right. Play turns into Stop in the same place. Pressing anywhere else on the card selects the voice. \"Sample unavailable\" appears as text under the description.",
   "B": "A labelled Play or Stop button on its own line at the bottom of each card. Cards become taller.",
   "C": "One player above the cards that plays the selected voice. An editor must select a voice to hear it."
  },
  "recommendation": "A",
  "rationale": "It matches the image and keeps the cards compact. Option C conflicts with the rule that playing doesn't change the selection.",
  "requirements": [
   "spec.md#functional-requirements"
  ],
  "findings": [],
  "evidence": [],
  "presented": {
   "gate": "clarify",
   "revision": "1f866bb",
   "presentation_id": "C152-1",
   "status": "ready"
  }
 },
 {
  "feature": "152-channels-voice-samples",
  "id": "Q2",
  "question": "Does this change need a new diagram in the documentation?",
  "decision": "diagram",
  "scope": "Documentation of this feature",
  "premises": [
   "No new service, storage or job is added"
  ],
  "consequences": "Adds or removes a diagram and its index entry.",
  "prerequisites": [],
  "options": {
   "A": "Not required. The user guide describes the button, and the instructions for the script are written as steps.",
   "B": "Required. Add a diagram of how a clip is created, checked and played."
  },
  "recommendation": "A",
  "rationale": "There is one button and one short manual procedure, so text explains it well.",
  "requirements": [
   "spec.md#functional-requirements"
  ],
  "findings": [],
  "evidence": [],
  "presented": {
   "gate": "clarify",
   "revision": "1f866bb",
   "presentation_id": "C152-1",
   "status": "ready"
  }
 },
 {
  "feature": "152-channels-voice-samples",
  "id": "Q3",
  "question": "When should a card say \"Sample unavailable\" for a voice that has no clip?",
  "decision": "missing-sample-state",
  "scope": "Voices of the catalog without a clip in the app",
  "premises": [
   "The first step can ship without any clips",
   "The app can tell which clips it contains"
  ],
  "consequences": "Sets the state of the card when the page opens and its tests.",
  "prerequisites": [],
  "options": {
   "A": "As soon as the page opens, with the play button disabled. A clip that exists but fails to play shows the text after the press.",
   "B": "Only after the editor presses play. Until then the card looks as if it had a sample."
  },
  "recommendation": "A",
  "rationale": "The editor sees what is available without trying each card.",
  "requirements": [
   "spec.md#functional-requirements"
  ],
  "findings": [],
  "evidence": [],
  "presented": {
   "gate": "clarify",
   "revision": "1f866bb",
   "presentation_id": "C152-1",
   "status": "ready"
  }
 },
 {
  "feature": "152-channels-voice-samples",
  "id": "Q4",
  "question": "Which sentence should every voice say, translated into its own language?",
  "decision": "sample-sentence",
  "scope": "The fixed sentence for each of the 7 languages in the catalog",
  "premises": [
   "The sentence is the same for every voice of a language",
   "A clip is at most 8 seconds long"
  ],
  "consequences": "Fixes the text that the script sends and that reviewers listen for.",
  "prerequisites": [],
  "options": {
   "A": "\"Hello, and thank you for calling; how can I help you today?\"",
   "B": "\"Your appointment is on Tuesday, the fourteenth of May, at half past ten.\"",
   "C": "\"Hello, how can I help you today?\""
  },
  "recommendation": "A",
  "rationale": "It sounds like the start of a real call, names no company and should fit within 8 seconds. You would see the seven translations in the plan before you approve it.",
  "requirements": [
   "spec.md#functional-requirements"
  ],
  "findings": [],
  "evidence": [],
  "presented": {
   "gate": "clarify",
   "revision": "1f866bb",
   "presentation_id": "C152-1",
   "status": "ready"
  }
 },
 {
  "feature": "152-channels-voice-samples",
  "id": "Q5",
  "question": "How should the clips be added after the button and the script are ready?",
  "decision": "clip-delivery",
  "scope": "Delivery of the second step in #152",
  "premises": [
   "Merging this pull request closes #152",
   "Creating the clips needs a person with access to the Azure deployment"
  ],
  "consequences": "Sets the scope of the tasks and when this pull request can merge.",
  "prerequisites": [],
  "options": {
   "A": "Merge this pull request without clips, which closes #152. A maintainer opens a small follow-up issue for running the script, listening and adding the clips.",
   "B": "Keep this pull request open until a maintainer has run the script, listened to the clips and had them added here."
  },
  "recommendation": "A",
  "rationale": "The issue allows the first step to merge alone, and the follow-up issue keeps the open work visible.",
  "requirements": [
   "spec.md#functional-requirements"
  ],
  "findings": [],
  "evidence": [],
  "presented": {
   "gate": "clarify",
   "revision": "1f866bb",
   "presentation_id": "C152-1",
   "status": "ready"
  }
 }
]
```

</details>
