---
feature: 619-listening-sounds
gate: clarify
round: 1
status: answered
presentation_id: C619-1
---

# Open questions: clarify round 1

Presentation ID: **C619-1**

Q1 is answered, and nothing is open.

## Q1: Sound across the end of a turn

**Question:** If Allegro's "Mm-hmm" or "Okay" starts just before the caller stops and ends just after, does the wait for the answer go on?

Why it matters: The caller asks "Where is my order?", Allegro says "Mm-hmm" over the last word, and the real answer comes 5 seconds later. Today the judge passes this call with a slowest answer of 0 seconds, and Quality leaves the turn out. With A, both measure 5 seconds, and the judge fails the call.

**Recommended:** Option A: It is the rule of #588 without an exception, and it doesn't hide a slow answer. The price is that a lone "Okay." that begins over the caller's last word no longer counts as an answer.

| Option | Description |
| --- | --- |
| A | Yes. The sound is no answer, and the wait runs from the caller's last word to Allegro's next words. If only "Okay" comes, the turn has no answer. |
| B | No. The sound is the answer, as today. Real words that come much later aren't measured. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-003 and the first edge case in the [spec](spec.md).
Not affected: a sound that ends before the caller stops is never an answer, and one that begins after the caller has stopped is an answer as today.

**Answer:** A, by @marvinbuss on 2026-12-30
([comment](https://github.com/PerfectThymeTech/allegro/pull/627#issuecomment-8218816242)):
"An honest measurement matters more than a good number." The spec has it in FR-003, the
first edge case, scenarios 4 and 5 of User Story 1, and SC-002.

## Record for the agent

The published choice with its answer.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:ec1a1e26a8c1ce2f1f8f91f396fb5811ca9681a3",
  "presentation_id": "C619-1",
  "ready_ids": [
   "Q1"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "619-listening-sounds",
   "id": "Q1",
   "question": "If Allegro's \"Mm-hmm\" or \"Okay\" starts just before the caller stops and ends just after, does the wait for the answer go on?",
   "decision": "wait-after-crossing-sound",
   "scope": "A listening sound of Allegro that begins while the caller speaks and ends after the caller stopped; judge, slowest answer and response time.",
   "premises": [
    "The issue asks for the rule of #588 for both speakers.",
    "That rule looks only at when a sound begins, not when it ends."
   ],
   "consequences": "Decides whether a slow answer after such a sound is measured, and whether a lone Okay is an answer.",
   "prerequisites": [],
   "options": {
    "A": "Yes. The sound is no answer, and the wait runs from the caller's last word to Allegro's next words. If only \"Okay\" comes, the turn has no answer.",
    "B": "No. The sound is the answer, as today. Real words that come much later aren't measured.",
    "Short": "Provide a different short answer (5 words)"
   },
   "recommendation": "A",
   "rationale": "A is the rule of #588 without an exception and doesn't hide a slow answer.",
   "requirements": [
    "specs/619-listening-sounds/spec.md#requirements"
   ],
   "findings": [],
   "evidence": [
    {
     "feature": "619-listening-sounds",
     "authority": "human",
     "author": "@marvinbuss",
     "answer": "Yes. The sound is no answer, and the wait runs from the caller's last word to Allegro's next words. If only \"Okay\" comes, the turn has no answer.",
     "source": "https://github.com/PerfectThymeTech/allegro/pull/627#issuecomment-8218816242",
     "revision": "commit:ec1a1e26a8c1ce2f1f8f91f396fb5811ca9681a3",
     "scope": "A listening sound of Allegro that begins while the caller speaks and ends after the caller stopped; judge, slowest answer and response time.",
     "premises": [
      "The issue asks for the rule of #588 for both speakers.",
      "That rule looks only at when a sound begins, not when it ends."
     ],
     "rationale": "Explicit reply to Q1 in clarify"
    }
   ],
   "presented": {
    "gate": "clarify",
    "revision": "commit:ec1a1e26a8c1ce2f1f8f91f396fb5811ca9681a3",
    "presentation_id": "C619-1",
    "status": "settled"
   }
  }
 ]
}
```
