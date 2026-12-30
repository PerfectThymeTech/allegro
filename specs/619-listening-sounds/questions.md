---
feature: 619-listening-sounds
gate: clarify
round: 1
status: open
presentation_id: C619-1
---

# Open questions: clarify round 1

Presentation ID: **C619-1**

Answer on the pull request with one comment that starts with `@copilot`. To accept
the recommendation:

`@copilot C619-1 Q1: yes`

Or name the other option: `@copilot C619-1 Q1: B`. The answer doesn't approve the
implementation; that is a separate question after the plan.

## Ready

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

## Blocked

None.

## Settled

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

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
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:ec1a1e26a8c1ce2f1f8f91f396fb5811ca9681a3",
    "presentation_id": "C619-1",
    "status": "ready"
   }
  }
 ]
}
```
