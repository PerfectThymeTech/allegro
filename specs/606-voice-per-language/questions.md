---
feature: 606-voice-per-language
gate: clarify
round: 1
status: answered
presentation_id: P606C1
---

# Open questions: clarify round 1

Presentation ID: **P606C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all four recommendations:

`@copilot P606C1 Q1: yes, Q2: yes, Q3: yes, Q4: yes`

To choose something else, name the letter or give a short answer, for example
`Q3: C`. Questions that you leave out stay open. This doesn't approve the
implementation; that question comes after the plan.

## Answers

Q1: A, Q2: A, Q3: A, Q4: A, each with extra conditions, in
[@marvinbuss's comment](https://github.com/PerfectThymeTech/allegro/pull/634#issuecomment-8224967513).
They are integrated in the clarifications of the [spec](spec.md#clarifications).

## Ready

## Q1: Where the expected language comes from

**Question:** Where does the expected language of a call come from? (FR-006, FR-011)

Why it matters: Allegro has no such setting today, and no telephone line that could tell. Without one, a German voice would never be used.

**Recommended:** Option A: An editor can use the feature at once, and it works without telephony. As long as nothing names a language for a single call, the workflow's calls use only the voice of that one language; the others are heard in tests. Telephone lines can name the language later.

| Option | Description |
| --- | --- |
| A | A setting "Expected language" on Channels, published with the workflow, English by default. In Test Lab, a tester can choose another language for one test. |
| B | Only the test names it: a choice in Test Lab and the simulated caller. Every other call is expected in English until telephony exists. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-006, FR-011 in the [spec](spec.md#functional-requirements).
Scope and consequences: expected language of calls. Decides the settings on Channels and in Test Lab.

## Q2: Language of the greeting

**Question:** Should the call also greet in its expected language? (FR-009, FR-018)

Why it matters: The shipped texts say "Start in English". A German voice would then greet in English, with a German accent.

**Recommended:** Option A: Otherwise the first sentence gives the AI away, only the other way round. An editor with an own text changes the sentence there; Channels can point that out.

| Option | Description |
| --- | --- |
| A | Yes. With the shipped voice text, the voice starts in the expected language. An own voice text is sent unchanged. |
| B | No. Only the voice changes. Every call with the shipped text still greets in English. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-009, FR-018 in the [spec](spec.md#functional-requirements).
Scope and consequences: greeting of voice calls. Changes the instructions for calls that are expected in another language, and needs an evaluation before release.

## Q3: Language of a simulated caller

**Question:** How does a call from a simulated caller get its expected language? (FR-012)

Why it matters: A caller has only a free text such as "German, neutral" today, and Allegro doesn't evaluate it.

**Recommended:** Option A: A choice from a list is reliable, and existing callers stay as they are. Reading the free text would guess, for example with "Swiss German" or "English with a German accent".

| Option | Description |
| --- | --- |
| A | The caller gets an optional choice of language. Without it, the language of the workflow counts. |
| B | Allegro reads it from the free text when that begins with the name of a language. |
| C | Always the language of the workflow. The caller has no language of its own for this. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-012 in the [spec](spec.md#functional-requirements).
Scope and consequences: calls from simulated callers. Decides whether a simulated caller gets a new optional field.

## Q4: Voices for a language

**Question:** Which voices can an editor choose for a language? (FR-002, FR-003)

Why it matters: The catalog has a language for each voice, for example Nuri, Juni and Flitz for German. The samples are planned in that language only.

**Recommended:** Option A: This is what avoids the accent, and one sample per voice is enough. The voice used otherwise can still be any voice.

| Option | Description |
| --- | --- |
| A | Only the voices that were made for that language. |
| B | Every voice. Listening to each one in the chosen language then needs up to 7 samples per voice instead of 1. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-002, FR-003 in the [spec](spec.md#functional-requirements).
Scope and consequences: voices offered on Channels. Decides the lists on Channels and the number of samples.

## Blocked

None.

## Settled

None.

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:0b502cf269b25617ef997b637d4e3057a89e3faa",
  "presentation_id": "P606C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3",
   "Q4"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "606-voice-per-language",
   "id": "Q1",
   "question": "Where does the expected language of a call come from?",
   "decision": "expected-language-source",
   "scope": "expected language of calls",
   "premises": [
    "No setting or telephone line names a language today"
   ],
   "consequences": "Decides the settings on Channels and in Test Lab",
   "prerequisites": [],
   "options": {
    "A": "A setting \"Expected language\" on Channels, published with the workflow, English by default. In Test Lab, a tester can choose another language for one test.",
    "B": "Only the test names it: a choice in Test Lab and the simulated caller. Every other call is expected in English until telephony exists.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "An editor can use the feature at once, and it works without telephony. As long as nothing names a language for a single call, the workflow's calls use only the voice of that one language; the others are heard in tests. Telephone lines can name the language later.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:0b502cf269b25617ef997b637d4e3057a89e3faa",
    "presentation_id": "P606C1",
    "status": "ready"
   }
  },
  {
   "feature": "606-voice-per-language",
   "id": "Q2",
   "question": "Should the call also greet in its expected language?",
   "decision": "greeting-language",
   "scope": "greeting of voice calls",
   "premises": [
    "The shipped texts say Start in English",
    "Own texts are sent unchanged"
   ],
   "consequences": "Changes the instructions for calls that are expected in another language, and needs an evaluation before release",
   "prerequisites": [],
   "options": {
    "A": "Yes. With the shipped voice text, the voice starts in the expected language. An own voice text is sent unchanged.",
    "B": "No. Only the voice changes. Every call with the shipped text still greets in English.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Otherwise the first sentence gives the AI away, only the other way round. An editor with an own text changes the sentence there; Channels can point that out.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:0b502cf269b25617ef997b637d4e3057a89e3faa",
    "presentation_id": "P606C1",
    "status": "ready"
   }
  },
  {
   "feature": "606-voice-per-language",
   "id": "Q3",
   "question": "How does a call from a simulated caller get its expected language?",
   "decision": "caller-language",
   "scope": "calls from simulated callers",
   "premises": [
    "The language and accent of a caller is free text"
   ],
   "consequences": "Decides whether a simulated caller gets a new optional field",
   "prerequisites": [],
   "options": {
    "A": "The caller gets an optional choice of language. Without it, the language of the workflow counts.",
    "B": "Allegro reads it from the free text when that begins with the name of a language.",
    "C": "Always the language of the workflow. The caller has no language of its own for this.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "A choice from a list is reliable, and existing callers stay as they are. Reading the free text would guess, for example with \"Swiss German\" or \"English with a German accent\".",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:0b502cf269b25617ef997b637d4e3057a89e3faa",
    "presentation_id": "P606C1",
    "status": "ready"
   }
  },
  {
   "feature": "606-voice-per-language",
   "id": "Q4",
   "question": "Which voices can an editor choose for a language?",
   "decision": "offered-voices",
   "scope": "voices offered on Channels",
   "premises": [
    "Each voice of the catalog has one language",
    "One sample per voice, in its own language"
   ],
   "consequences": "Decides the lists on Channels and the number of samples",
   "prerequisites": [],
   "options": {
    "A": "Only the voices that were made for that language.",
    "B": "Every voice. Listening to each one in the chosen language then needs up to 7 samples per voice instead of 1.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "This is what avoids the accent, and one sample per voice is enough. The voice used otherwise can still be any voice.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:0b502cf269b25617ef997b637d4e3057a89e3faa",
    "presentation_id": "P606C1",
    "status": "ready"
   }
  }
 ]
}
```
