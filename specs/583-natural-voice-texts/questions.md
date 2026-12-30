---
feature: 583-natural-voice-texts
gate: clarify
round: 1
status: answered
presentation_id: P583C1
---

# Open questions: clarify round 1

Presentation ID: **P583C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all four recommendations:

`@copilot P583C1 Q1: yes, Q2: yes, Q3: yes, Q4: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: Language of the first words

**Question:** When may the voice leave English at the start of a call, before the caller has said a whole sentence?

Why it matters: The greeting is always in English. A caller may begin with "Ja, Rechnung bitte", which is German but not a whole sentence. The issue's rule would answer it in English.

**Recommended:** Option A: The first words tell which language the caller speaks. Later, the strict rule from the issue protects the conversation.

| Option | Description |
| --- | --- |
| A | A short phrase of two or more clear words is enough for the first change. A single word, a name or a number isn't. After that, only a whole sentence changes the language. |
| B | Always only a whole sentence, also at the start. "Ja, Rechnung bitte" gets an answer in English. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001 and the edge cases in the [spec](spec.md).

## Q2: Text conversations

**Question:** Should the new language rule also apply to text conversations?

Why it matters: Voice and text use the same sentence today, but the issue speaks only of the voice. If only voice changes, there are two language rules from then on.

**Recommended:** Option A: A single foreign word or a name shouldn't change the language of a chat either, and one rule is easier to maintain.

| Option | Description |
| --- | --- |
| A | Yes. Text gets the same rule, and nothing else in the text rules changes. |
| B | No. Text keeps today's sentence, and voice gets its own. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-002 and the edge cases in the [spec](spec.md).

## Q3: When the voice acknowledges

**Question:** When may the voice say a few words such as "Sure, one second." before an answer?

Why it matters: The voice can't know how long an answer takes, and it hands nearly every request to the agents. If each handover counts as "longer", nearly every answer starts with such words again. After a few seconds of waiting, the application adds its own remark anyway.

**Recommended:** Option A: The caller soon hears a sign after a real request, without the repetition from the test calls.

| Option | Description |
| --- | --- |
| A | Only when something must be looked up or done, and not in two answers in a row. Otherwise the voice starts with the answer. |
| B | Never by itself. Only the application's remark breaks the silence, so a caller may hear nothing for a few seconds. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-003 in the [spec](spec.md).

## Q4: Proof in int

**Question:** Which result must the check in int reach before the release?

Why it matters: Tests can prove only what the voice is told, not what it does. The new texts reach `int` after the merge, so the check comes between merge and release.

**Recommended:** Option A: The same calls showed the errors, so the results can be compared. The constitution requires a recorded check before the release.

| Option | Description |
| --- | --- |
| A | Repeat the 20 simulated calls, some in German. No wrong change of language, no promise taken back, every order number correct, the caller heard in every call, and a phrase such as "I'll check that" before at most one in three answers. |
| B | Five calls that a person listens to, in English and German, with the same expectations but no counting. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: SC-003 in the [spec](spec.md).

## Blocked

None.

## Settled

@marvinbuss answered all four questions in [this comment](https://github.com/PerfectThymeTech/allegro/pull/592#issuecomment-8207073807).

- **Q1**: Option A.
- **Q2**: Option A.
- **Q3**: Option A. A question that the voice can answer itself, such as "what did you
  say?", never gets an acknowledgement.
- **Q4**: Option A. The 20 calls of runs 20 and 21 are the baseline. The maintainer repeats
  them after the deployment and records the result.

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:e818a898de98023ad70c2c9ff3e2af9ef7144a68",
  "presentation_id": "P583C1",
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
   "feature": "583-natural-voice-texts",
   "id": "Q1",
   "question": "When may the voice leave English at the start of a call, before the caller has said a whole sentence?",
   "decision": "first-words-language",
   "scope": "The start of a voice call, before the caller has said a whole sentence.",
   "premises": [
    "The greeting is always in English.",
    "The issue lets only a whole sentence change the language."
   ],
   "consequences": "Decides the start of a call in FR-001 and the wording of the language rule.",
   "prerequisites": [],
   "options": {
    "A": "A short phrase of two or more clear words is enough for the first change. A single word, a name or a number isn't. After that, only a whole sentence changes the language.",
    "B": "Always only a whole sentence, also at the start. \"Ja, Rechnung bitte\" gets an answer in English.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The first words tell which language the caller speaks. Later, the strict rule from the issue protects the conversation.",
   "requirements": [
    "spec.md#functional-requirements",
    "spec.md#edge-cases"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:e818a898de98023ad70c2c9ff3e2af9ef7144a68",
    "presentation_id": "P583C1",
    "status": "ready"
   }
  },
  {
   "feature": "583-natural-voice-texts",
   "id": "Q2",
   "question": "Should the new language rule also apply to text conversations?",
   "decision": "text-language-rule",
   "scope": "The default platform rules for text conversations.",
   "premises": [
    "Voice and text share one language rule today.",
    "The issue names only the voice texts."
   ],
   "consequences": "Decides FR-002 and whether the default text rules change.",
   "prerequisites": [],
   "options": {
    "A": "Yes. Text gets the same rule, and nothing else in the text rules changes.",
    "B": "No. Text keeps today's sentence, and voice gets its own.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "A single foreign word or a name shouldn't change the language of a chat either, and one rule is easier to maintain.",
   "requirements": [
    "spec.md#functional-requirements",
    "spec.md#edge-cases"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:e818a898de98023ad70c2c9ff3e2af9ef7144a68",
    "presentation_id": "P583C1",
    "status": "ready"
   }
  },
  {
   "feature": "583-natural-voice-texts",
   "id": "Q3",
   "question": "When may the voice say a few words such as \"Sure, one second.\" before an answer?",
   "decision": "acknowledgement-moment",
   "scope": "What the voice says by itself before an answer.",
   "premises": [
    "The voice hands nearly every request to the agents.",
    "The application speaks a remark during longer waits."
   ],
   "consequences": "Decides FR-003 and the wording of the acknowledgement rule.",
   "prerequisites": [],
   "options": {
    "A": "Only when something must be looked up or done, and not in two answers in a row. Otherwise the voice starts with the answer.",
    "B": "Never by itself. Only the application's remark breaks the silence, so a caller may hear nothing for a few seconds.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The caller soon hears a sign after a real request, without the repetition from the test calls.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:e818a898de98023ad70c2c9ff3e2af9ef7144a68",
    "presentation_id": "P583C1",
    "status": "ready"
   }
  },
  {
   "feature": "583-natural-voice-texts",
   "id": "Q4",
   "question": "Which result must the check in int reach before the release?",
   "decision": "int-check",
   "scope": "The check of the new texts with real calls in int.",
   "premises": [
    "The issue is based on 20 simulated calls in int.",
    "The constitution requires a recorded check of changed texts before the release."
   ],
   "consequences": "Decides SC-003 and the check that the maintainer runs before the release.",
   "prerequisites": [],
   "options": {
    "A": "Repeat the 20 simulated calls, some in German. No wrong change of language, no promise taken back, every order number correct, the caller heard in every call, and a phrase such as \"I'll check that\" before at most one in three answers.",
    "B": "Five calls that a person listens to, in English and German, with the same expectations but no counting.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The same calls showed the errors, so the results can be compared. The constitution requires a recorded check before the release.",
   "requirements": [
    "spec.md#success-criteria"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:e818a898de98023ad70c2c9ff3e2af9ef7144a68",
    "presentation_id": "P583C1",
    "status": "ready"
   }
  }
 ]
}
```
