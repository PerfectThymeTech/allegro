---
feature: 577-question-reopens
gate: clarify
round: 1
status: answered
presentation_id: C577-1
---

# Open questions: clarify round 1

The one question of this round is answered.

## Ready

## Q1: Question before a cancel

**Question:** Should this repair also close the question before a cancel (Cancel run) on the next visit? (FR-004)

Why it matters: The issue asked to check it. The question before a cancel has the same gap on Quality and on Simulated callers: after a reload or another page it is open again, even if the run has ended. It can't cancel another run.

**Recommended:** Option A: it is the same fault with a small change on each page, and one pull request saves you a second issue, approval and review.

| Option | Description |
| --- | --- |
| A | Yes, on both pages: Quality and Simulated callers. |
| B | Only on Quality. Simulated callers keeps the gap and gets its own issue. |
| C | No, only the question before a run. The question before a cancel gets its own issue. |
| Short | A different answer in up to 5 words |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements) and the next
step of [#577](https://github.com/PerfectThymeTech/allegro/issues/577).
Scope, premises and consequences: the question before a run is repaired in every
case. B and C leave a known gap for a separate issue.

**Answer:** A, on both pages, with one test for each question, by @marvinbuss on
2026-12-30 ([comment](https://github.com/PerfectThymeTech/allegro/pull/578#issuecomment-8204969257)).

## Blocked

None.

## Settled

- Q1: A, see the answer above. Covers: [FR-004](spec.md#functional-requirements).

## Record

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:795a175f69c9e1d2d98ed980faf89649a3aa382d",
  "presentation_id": "C577-1",
  "ready_ids": [
   "Q1"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "577-question-reopens",
   "id": "Q1",
   "question": "Should this repair also close the question before a cancel (Cancel run) on the next visit?",
   "decision": "cancel-question-scope",
   "scope": "Question before a cancel on Quality and Simulated callers",
   "premises": [
    "The question before a cancel stays open on both pages after a reload and after another page.",
    "Datasets has no gap."
   ],
   "consequences": "A changes both pages, B only Quality, C neither for the cancel; B and C leave a known gap for a separate issue.",
   "prerequisites": [],
   "options": {
    "A": "Yes, on both pages: Quality and Simulated callers.",
    "B": "Only on Quality. Simulated callers keeps the gap and gets its own issue.",
    "C": "No, only the question before a run. The question before a cancel gets its own issue."
   },
   "recommendation": "A",
   "rationale": "Option A: it is the same fault with a small change on each page, and one pull request saves you a second issue, approval and review.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/issues/577",
    "specs/577-question-reopens/spec.md"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:795a175f69c9e1d2d98ed980faf89649a3aa382d",
    "presentation_id": "C577-1",
    "status": "ready"
   }
  }
 ]
}
```
