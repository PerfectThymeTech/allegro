---
feature: 584-ask-before-goodbye
gate: clarify
round: 1
status: answered
presentation_id: P584C1
---

# Open questions: clarify round 1

Answered on 2026-12-30 with option A for Q1 in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/593#issuecomment-8206859948).

Presentation ID: **P584C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept the recommendation:

`@copilot P584C1 Q1: yes`

You can also name a letter, for example `Q1: B`. The answer doesn't approve the
implementation; that is a separate question after the plan.

## Ready

## Q1: Asked for a moment

**Question:** How should Allegro notice that the caller asked for a moment?

Why it matters: Such a caller gets at least 60 seconds before Allegro asks whether they are still there. In the call you saw, Allegro answered "No problem. Take your time.", but nothing in the application noticed it.

**Recommended:** Option A: It is the signal that the issue suggests, and it covers the call you saw. If a phrase or language isn't on the list, the caller still gets the question at the normal idle limit and isn't cut off.

| Option | Description |
| --- | --- |
| A | By Allegro's own answer: a short list of fixed phrases such as "Take your time", in English and German. |
| B | By the caller's words as well, such as "One moment", also in English and German. This also works when Allegro words its answer differently, but it can misread the caller more often. |
| C | Not at all for now. Every caller gets the question at the normal idle limit, without the 60 seconds. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-004 and FR-005 in the [spec](spec.md).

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
  "revision": "commit:920bdd41fb361d32ba12e7784d4bbc5ce771849b",
  "presentation_id": "P584C1",
  "ready_ids": [
   "Q1"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "584-ask-before-goodbye",
   "id": "Q1",
   "question": "How should Allegro notice that the caller asked for a moment?",
   "decision": "moment-signal",
   "scope": "Voice calls in which the caller asks for time.",
   "premises": [
    "The issue asks for the simplest reliable signal without an extra model call.",
    "The voice model usually agrees on its own, and no separate signal for it is known.",
    "The words of both sides are already available as text during the call."
   ],
   "consequences": "Decides which callers get at least 60 seconds before the question, and in which languages.",
   "prerequisites": [],
   "options": {
    "A": "By Allegro's own answer: a short list of fixed phrases such as \"Take your time\", in English and German.",
    "B": "By the caller's words as well, such as \"One moment\", also in English and German. This also works when Allegro words its answer differently, but it can misread the caller more often.",
    "C": "Not at all for now. Every caller gets the question at the normal idle limit, without the 60 seconds.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It is the signal that the issue suggests, and it covers the call you saw. If a phrase or language isn't on the list, the caller still gets the question at the normal idle limit and isn't cut off.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:920bdd41fb361d32ba12e7784d4bbc5ce771849b",
    "presentation_id": "P584C1",
    "status": "ready"
   }
  }
 ]
}
```
