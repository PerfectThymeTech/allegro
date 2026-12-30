---
feature: 604-say-ai-once
gate: clarify
round: 1
status: answered
presentation_id: P604C1
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. **Presentation ID: P604C1**

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P604C1 Q1: A, Q2: yes, Q3: yes, Q4: B, Q5: yes`.
- **In a live agent session**, answer in chat and name the ID too.

You can answer all of them or only some. Omitted questions stay open.
`Q2: yes` accepts the recommendation. A short answer has at most five words.

```json
{"presentation": {"gate": "clarify", "revision": "commit:5117979e52a8c567df7aab040b54e9ae54de2a72", "presentation_id": "P604C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}}
```

## Settled

[@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/613#issuecomment-8216325708) answered `Q1: A, Q2: A, Q3: A, Q4: A, Q5: A`. The reply names no presentation ID. P604C1
is the only list ever posted, and the reply came after it and answers every question by its
number. The questions stay below as they were presented.

## Ready

## Q1: The editor's own words

**Question:** Where can an editor choose the words, and what applies without own words? (FR-007)

Why it matters: The issue lets the editor choose the words but not switch it off. Today there is no field for them: the greeting is written anew for each conversation from the prompt of the Welcome agent.

**Recommended:** Option A: one field is quick to fill in, always works, and Channels can show clearly where the words come from.

| Option | Description |
| --- | --- |
| A | One text in Channels, for example "your digital assistant". In a greeting in another language, Allegro says the same in that language. If it is empty, prepared words in English and German are used, and other languages get the same meaning |
| B | One text per language in Channels. The editor controls every word, but has to fill in and maintain each language. A language without a text uses the prepared words or the same meaning |
| C | No new field. The editor writes it into the prompt of the Welcome agent, and Allegro adds the default words if they are missing. Channels then only shows the default words |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-007](spec.md#functional-requirements).
Scope, premises and consequences: Voice calls and text conversations. There is no stored greeting text today. Empty words never switch it off. With A and B, the published settings get one more optional value. With A, the exact words in other languages can vary a little.

## Q2: What already says it

**Question:** Which words in a greeting count as already saying it, so that nothing is added? (FR-002)

Why it matters: If too much counts, some people are never told. If too little counts, they hear it twice. The European Commission asks for a clear notice, and your example says "digital assistant", not "AI".

**Recommended:** Option A: it fits your example and still leaves out words that could also mean a person.

| Option | Description |
| --- | --- |
| A | Clear words for a machine: "AI", "bot", or a "digital", "virtual" or "automated" assistant, and the same in other languages. "Allegro" or "your assistant" alone doesn't count |
| B | Only "AI" or "artificial intelligence". This is the clearest, but the default words then become "your AI assistant", and a greeting with "digital assistant" gets an addition |
| C | Any "assistant" counts. Fewer greetings get an addition, but some people won't notice that it is an AI |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-002](spec.md#functional-requirements).
Scope, premises and consequences: Voice calls and text conversations. If it isn't clear whether a greeting says it, it is added. The rule applies to greetings from an editor's own prompt and to own words in Channels. It is a product decision, not legal advice.

## Q3: Conversations without a greeting

**Question:** What should happen if a conversation starts without a greeting? (FR-004)

Why it matters: A caller who speaks at once, or whose greeting takes longer than 5 seconds, hears no greeting today. Programs can also start a text conversation with a question, and then get no greeting either. These people would never be told.

**Recommended:** Option A: everybody is told, and nobody waits longer for it.

| Option | Description |
| --- | --- |
| A | The first answer says it once, for example "This is Allegro, your digital assistant. Your order …". This also applies to text conversations that start with a question |
| B | As A, but only for voice calls. Programs that start a text conversation with a question must tell people themselves |
| C | Nothing. Only a greeting says it, so some people are told only if they ask |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).
Scope, premises and consequences: Voice calls and text conversations. A voice greeting is skipped when the caller speaks first and dropped after 5 seconds. With A, the first text answer to existing programs gets half a sentence more. With C, "exactly once" doesn't hold for every conversation.

## Q4: Language of the greeting

**Question:** When should a greeting be in a language other than English? (FR-003)

Why it matters: You ask for tests in German and in one more language, but Allegro is told today to greet in English, even if an editor's prompt asks for German.

**Recommended:** Option A: German greetings become possible without a new setting, and nothing changes for everybody else.

| Option | Description |
| --- | --- |
| A | When the editor's own Welcome prompt asks for it. Otherwise the greeting stays in English |
| B | Never in this feature. Greetings stay in English, and another language only matters when the first answer has to say it |
| C | When a new setting in Channels names the language of the greeting. This makes the feature larger |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-003](spec.md#functional-requirements).
Scope, premises and consequences: Voice calls and text conversations. The greeting is requested in English today. With A, a workflow whose prompt already asks for another language starts to greet in it. The language during the rest of the conversation follows today's rule.

## Q5: Honest answer

**Question:** Should the rule for an honest answer also apply when an editor has written own texts? (FR-006)

Why it matters: The speaking voice gets only the voice instructions. If the rule is just part of the default text, it is missing wherever an editor has replaced that text.

**Recommended:** Option A: an honest answer shouldn't depend on what an editor wrote, and the list of known texts in #594 doesn't have to grow.

| Option | Description |
| --- | --- |
| A | Yes. Allegro always adds a short fixed rule to the texts for voice and text, also to own ones. Channels says so. The default texts stay as they are |
| B | No. The rule becomes part of the default texts, so it is missing from own texts. The list of known texts in #594 has to be extended |
| C | Add no rule and rely on the model to answer honestly. This can't be guaranteed or tested |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-006](spec.md#functional-requirements).
Scope, premises and consequences: Voice calls and text conversations. The voice instructions can be replaced by an editor. #594 keeps a list of known default texts. With A, every conversation gets one or two more sentences of instructions. An editor can't remove them, but sees that they are added.
