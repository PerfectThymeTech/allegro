---
feature: 542-answer-ends-wait
gate: clarify
round: 1
status: answered
presentation_id: P542C1
---

# Open questions: clarify round 1

Answered on 2026-12-29 with option A for Q1, Q2 and Q3 in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/546#issuecomment-8179923198).

Presentation ID: **P542C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all three recommendations:

`@copilot P542C1 Q1: yes, Q2: yes, Q3: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: Sentences cut in the transcript

**Question:** Does "no sentence is cut in two" also cover how the transcript divides a sentence between two agents?

Why it matters: In your table, one spoken sentence is split between Routing and Billing Desk. The transcript starts a new part after a pause of 0.3 seconds when another agent has taken over, even in the middle of a sentence.

**Recommended:** Option A: When the remark and the answer are spoken separately, there is usually a real pause where the agents change. The fix stays small, and the check in int shows whether anything is left.

| Option | Description |
| --- | --- |
| A | No, only what the caller hears. The transcript keeps its rules. |
| B | Yes. The transcript also keeps a sentence whole, under the agent that began it. This adds a change in the management application. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: User Story 1 in the [spec](spec.md).

## Q2: Result of such a call

**Question:** Should this issue also change that such a call counts as "Resolved"?

Why it matters: The issue mentions it, but the suggested fix doesn't. By the documented rule, a call is resolved when a community answered the last request and the call ended normally. That was the case here, although the caller got no further.

**Recommended:** Option A: With the fix, the caller knows that it is their turn, so this case should become rare. Many callers also just stay silent once they have their answer, and option B would count those calls as not resolved.

| Option | Description |
| --- | --- |
| A | No. The rule stays, and a different rule gets its own issue. |
| B | Yes. A call that ends through silence right after an answer no longer counts as Resolved. This changes the documented rule and the numbers for all calls. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: the non-goals in the [spec](spec.md).

## Q3: The sentence after a failure

**Question:** Should the fixed sentence "I could not finish that, please try again." be treated like an answer?

Why it matters: When the work fails without a report, Allegro says this sentence at once. A remark that is still unspoken can then follow it, and the caller waits in the same way.

**Recommended:** Option A: The caller would be left waiting in the same way, and the same code can handle both.

| Option | Description |
| --- | --- |
| A | Yes. It waits for earlier remarks and reports within the same limits, and also says that waiting must not be mentioned afterwards. |
| B | No. Only answers of the agents change. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001 and FR-003 in the [spec](spec.md).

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
  "revision": "commit:6acb24b1068315c7cdcf2dcc7041451d891509c0",
  "presentation_id": "P542C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "542-answer-ends-wait",
   "id": "Q1",
   "question": "Does \"no sentence is cut in two\" also cover how the transcript divides a sentence between two agents?",
   "decision": "transcript-cut",
   "scope": "Voice calls and their transcript.",
   "premises": [
    "The issue asks for a fix that is as small as possible.",
    "The transcript starts a new part after 0.3 seconds of silence when another agent goes on."
   ],
   "consequences": "Decides whether the management application changes too.",
   "prerequisites": [],
   "options": {
    "A": "No, only what the caller hears. The transcript keeps its rules.",
    "B": "Yes. The transcript also keeps a sentence whole, under the agent that began it. This adds a change in the management application.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "When the remark and the answer are spoken separately, there is usually a real pause where the agents change. The fix stays small, and the check in int shows whether anything is left.",
   "requirements": [
    "spec.md#user-scenarios--testing"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:6acb24b1068315c7cdcf2dcc7041451d891509c0",
    "presentation_id": "P542C1",
    "status": "ready"
   }
  },
  {
   "feature": "542-answer-ends-wait",
   "id": "Q2",
   "question": "Should this issue also change that such a call counts as \"Resolved\"?",
   "decision": "resolved-result",
   "scope": "The outcome in the records of voice calls.",
   "premises": [
    "The documented rule counts a call as resolved when a community answered the last request and the call ended normally."
   ],
   "consequences": "Decides whether the rule for outcomes and its numbers change.",
   "prerequisites": [],
   "options": {
    "A": "No. The rule stays, and a different rule gets its own issue.",
    "B": "Yes. A call that ends through silence right after an answer no longer counts as Resolved. This changes the documented rule and the numbers for all calls.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "With the fix, the caller knows that it is their turn, so this case should become rare. Many callers also just stay silent once they have their answer, and option B would count those calls as not resolved.",
   "requirements": [
    "spec.md#non-goals"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:6acb24b1068315c7cdcf2dcc7041451d891509c0",
    "presentation_id": "P542C1",
    "status": "ready"
   }
  },
  {
   "feature": "542-answer-ends-wait",
   "id": "Q3",
   "question": "Should the fixed sentence \"I could not finish that, please try again.\" be treated like an answer?",
   "decision": "failure-line",
   "scope": "Voice calls in which the work of the agents fails.",
   "premises": [
    "The fixed sentence is sent at once today, without waiting for an earlier remark or report."
   ],
   "consequences": "Adds one more case to the requirements and the tests.",
   "prerequisites": [],
   "options": {
    "A": "Yes. It waits for earlier remarks and reports within the same limits, and also says that waiting must not be mentioned afterwards.",
    "B": "No. Only answers of the agents change.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The caller would be left waiting in the same way, and the same code can handle both.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:6acb24b1068315c7cdcf2dcc7041451d891509c0",
    "presentation_id": "P542C1",
    "status": "ready"
   }
  }
 ]
}
```
