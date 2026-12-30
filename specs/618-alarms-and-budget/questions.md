---
feature: 618-alarms-and-budget
gate: clarify
round: 1
status: answered
presentation_id: P618C1
---

# Open questions: clarify round 1

Answered on 2026-12-30 with option A for Q1, Q2 and Q3 in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/628#issuecomment-8218975194).
The comment also narrowed the budget to the account with the models, so the note about the
resource group below no longer applies.

Presentation ID: **P618C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all three recommendations:

`@copilot P618C1 Q1: yes, Q2: yes, Q3: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

What the issue already decided is not asked again. One consequence to know: the
50 EUR now cover everything in the resource group, not only the models and storage
of evaluation, so ordinary running costs alone can trigger the e-mails.

## Ready

## Q1: Reasons that raise the alarm

**Question:** Which of the three reasons of the event `test.alert` should raise the alarm?

Why it matters: The applications write this event for three reasons: a dependency failed three times in a row, a test was not cleaned up in time, or the first text of the answers was too slow. If the alarm takes every such event, it also reports slow answers, which is the kind of alarm you want to delete.

**Recommended:** Option A: It does what the name of the alarm says, and no latency alarm comes back unnoticed.

| Option | Description |
| --- | --- |
| A | Only repeated dependency failures (`dependency_failures`). |
| B | Dependency failures and tests that were not cleaned up (`cleanup_uncertain`). |
| C | All three, also slow answers (`latency_high`: 95 % of the first texts within 2 seconds is missed). |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001 and FR-002 in the [spec](spec.md).

## Q2: Number of events

**Question:** Should the alarm fire at the first such event within 15 minutes?

Why it matters: Today the alarm needs more than three matching lines. One event already stands for three failures in a row, and an application writes it at most once a minute for each kind of test. With the old number, a failure would have to continue for at least three minutes of failing tests if only one application and one kind of test are affected.

**Recommended:** Option A: The applications have already filtered out single failures. With only a few tests running, four events might never come together.

| Option | Description |
| --- | --- |
| A | Yes, at the first event. |
| B | No, keep today's number: from the fourth event within 15 minutes. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001 and User Story 1 in the [spec](spec.md).

## Q3: Deletions in the protected deployment

**Question:** May this pull request also let the protected deployment delete the latency alarm and a budget that is switched off?

Why it matters: The deployment refuses every plan that deletes something, except for a short list. Without a new exception, the next deployment of int stops at the latency alarm, and a budget could be switched on but not off again. The issue names only modules, tests and documents, so this script would be an addition.

**Recommended:** Option A: Both can be created again at any time and hold no data. The exception names exactly these two objects, and every other deletion stays blocked.

| Option | Description |
| --- | --- |
| A | Yes, for exactly these two objects, with tests. |
| B | Only for the latency alarm. Switching a budget off later needs another change. |
| C | No. You delete the latency alarm by hand in Azure before the deployment, and later a budget too. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-002 and FR-003 in the [spec](spec.md).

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
  "revision": "commit:3fa4862cb2f407d12956a9d9b5fd1df51a7d6e78",
  "presentation_id": "P618C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "618-alarms-and-budget",
   "id": "Q1",
   "question": "Which of the three reasons of the event test.alert should raise the alarm?",
   "decision": "alert-reasons",
   "scope": "The dependency alarm of every environment.",
   "premises": [
    "The issue chooses the event test.alert and deletes the latency alarm.",
    "Both applications write the event with the reasons dependency_failures, cleanup_uncertain and latency_high."
   ],
   "consequences": "Decides which problems send an e-mail.",
   "prerequisites": [],
   "options": {
    "A": "Only repeated dependency failures (dependency_failures).",
    "B": "Dependency failures and tests that were not cleaned up (cleanup_uncertain).",
    "C": "All three, also slow answers (latency_high: 95 % of the first texts within 2 seconds is missed).",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It does what the name of the alarm says, and no latency alarm comes back unnoticed.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:3fa4862cb2f407d12956a9d9b5fd1df51a7d6e78",
    "presentation_id": "P618C1",
    "status": "ready"
   }
  },
  {
   "feature": "618-alarms-and-budget",
   "id": "Q2",
   "question": "Should the alarm fire at the first such event within 15 minutes?",
   "decision": "alert-threshold",
   "scope": "The dependency alarm of every environment.",
   "premises": [
    "The event is written after three failures in a row within 60 seconds, at most once a minute per application and kind of test.",
    "The present default is more than 3 lines within 15 minutes, and no environment file sets another number."
   ],
   "consequences": "Decides how early the e-mail comes and how often a short disturbance causes one.",
   "prerequisites": [],
   "options": {
    "A": "Yes, at the first event.",
    "B": "No, keep today's number: from the fourth event within 15 minutes.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The applications have already filtered out single failures. With only a few tests running, four events might never come together.",
   "requirements": [
    "spec.md#functional-requirements",
    "spec.md#user-scenarios--testing"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:3fa4862cb2f407d12956a9d9b5fd1df51a7d6e78",
    "presentation_id": "P618C1",
    "status": "ready"
   }
  },
  {
   "feature": "618-alarms-and-budget",
   "id": "Q3",
   "question": "May this pull request also let the protected deployment delete the latency alarm and a budget that is switched off?",
   "decision": "delivery-deletions",
   "scope": "The protected deployment of every environment.",
   "premises": [
    "The deployment script blocks every deletion that is not on its list.",
    "The latency alarm exists in int today.",
    "The issue limits this pull request to the modules, their tests and the documents."
   ],
   "consequences": "Decides whether the deployment works without manual steps, and whether this pull request changes the deployment script.",
   "prerequisites": [],
   "options": {
    "A": "Yes, for exactly these two objects, with tests.",
    "B": "Only for the latency alarm. Switching a budget off later needs another change.",
    "C": "No. You delete the latency alarm by hand in Azure before the deployment, and later a budget too.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Both can be created again at any time and hold no data. The exception names exactly these two objects, and every other deletion stays blocked.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:3fa4862cb2f407d12956a9d9b5fd1df51a7d6e78",
    "presentation_id": "P618C1",
    "status": "ready"
   }
  }
 ]
}
```
