---
feature: 659-return-to-own-team
gate: analyze
round: 1
status: answered
presentation_id: R659-A1
---

# Open questions: analyze round 1

The first check of the plan and tasks, together with an independent review of the design, found six points.
Please decide five questions. Add one comment to the pull request:

`@copilot R659-A1 Q4: A, Q5: A, Q6: A, Q7: A, Q8: A`

`Q5: recommended` accepts a recommendation, and you can answer in up to ten words of your own. Questions that
you leave out stay open. `accept Q7: <reason>` or `accept Q8: <reason>` accepts the points of that question as
a known risk. This isn't the approval: that question follows once a new check finds nothing.

### Analysis scan

```json
{"revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987", "pass": 1, "finding_ids": ["F1", "F2", "F3", "F4", "F5", "F6"]}
```

| Point | Severity | Summary |
| --- | --- | --- |
| [F5](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/plan.md) | CRITICAL | Callers reach more agents, so the Enhanced track applies. The plan has no row for it, and no review by the affected owner is recorded or deferred. |
| [F1](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/code/backend/src/caller_runtime/services/conversation.py#L1696-L1721) | HIGH | The time kept for the answer is checked only when a step starts. A slow step that started earlier can use it up, and the caller hears an error. |
| [F2](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/code/backend/src/caller_runtime/services/conversation.py#L1405-L1441) | HIGH | The way back and the new text are never left out, so a request that just fits the input limit today can fail. |
| [F3](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/code/backend/src/caller_runtime/services/conversation_policy.py#L136-L139) | MEDIUM | If Routing has to answer in the last step, the unfinished transfer stays and limits the next request to its community. |
| [F4](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/tasks.md) | MEDIUM | Existing tests with exact texts have to change, but the tasks don't name them, so the checks of these commits would fail. |
| [F6](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/tasks.md) | LOW | The shortcut `<console>` is defined and never used. |

## Ready

## Q4: Review of the wider access

**Question:** When is the wider access reviewed, now that callers can reach more agents and their tools? (F5, CRITICAL)

Why it matters: The constitution asks for an independent review before you approve the design, unless you defer it.

**Recommended:** Option A: The change stays inactive until the image tags change and can be reverted.

| Option | Description |
| --- | --- |
| A | Defer it, as for #587: a review agent without a part in the design or the code checks the finished code before the image tags of int change. The review by people stays due before anybody else gets access, tracked in #297. |
| B | Another person reviews the design before you approve it. |

Depends on: none. Covers: [F5](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/plan.md) and [the requirement](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/.specify/memory/constitution.md#x-specification-before-code).
Scope, premises and consequences: The review of access that principle X requires for this change. Merging changes nothing in int, because its image tags are pinned. One person uses int, with made-up data. An independent review agent read the design and found the access checks sound. Decides who reviews the access and by when. The plan gets the threats, failures and cost in either case.

## Q5: Time for the answer

**Question:** How do we make sure that a request that went back and forth still ends in an answer when time runs short? (F1, HIGH)

Why it matters: You decided that a caller never hears an error because agents passed the request on. The plan doesn't guarantee that when one step is slow.

**Recommended:** Option A: It closes the gap for slow model steps, and a request that is handed on only once keeps its tools. A very slow tool or model can still use up the time.

| Option | Description |
| --- | --- |
| A | From 40 % of the actual time left, a request can't go back to an agent that already had it. If it came back earlier, a model step that hasn't said anything is stopped at that point, and the agent has to answer. A running tool call isn't stopped. |
| B | Keep the plan, and replace the error with a fixed sentence if time still runs out. |
| C | Keep the plan and name the gap as a known limit. |

Depends on: Q1. Covers: [F1](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/code/backend/src/caller_runtime/services/conversation.py#L1696-L1721) and [the requirement](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/spec.md#functional-requirements).
Scope, premises and consequences: Requests that return, or could return, to an agent that already had them, in text and voice. Q1: a caller must never hear an error because two agents passed the request on. Agent decision Q3 keeps the last 40 % of the time for the answer once a request came back. The time for a request can be configured and can be shorter near the end of a session. Refines Q3. A slow step in such a request can be stopped early.

## Q6: Very large requests

**Question:** What gives way if the way back makes a very large request exceed the input limit? (F2, HIGH)

Why it matters: A long conversation that just fits today would otherwise end in an error.

**Recommended:** Option A: What fits today still fits, without another model call while the caller waits.

| Option | Description |
| --- | --- |
| A | First the added sentence in the description, then the way back itself. The log says when it was left out. The text about a request that was passed on is shortened to one fixed sentence. |
| B | Summarize the conversation earlier so that everything fits. |

Depends on: none. Covers: [F2](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/code/backend/src/caller_runtime/services/conversation.py#L1405-L1441) and [the requirement](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/spec.md#functional-requirements).
Scope, premises and consequences: Model requests close to the configured input limit. Today only the further agents that Routing is offered can be left out. The way back adds up to about 1,000 characters, and the text about a request that was passed on comes on top. In this rare case an agent can't go back to its entry agent, although the issue says always.

## Q7: Unfinished transfer

**Question:** What happens to an unfinished transfer when Routing has to answer in the last step? (F3, MEDIUM)

Why it matters: Otherwise the caller's next question can only go to the community of the old transfer, also after a change of topic.

**Recommended:** Option A: The next question can then reach every community.

| Option | Description |
| --- | --- |
| A | It ends with that answer. If Routing asks a question earlier, the transfer goes on as today. |
| B | It stays, as today. |

Depends on: none. Covers: [F3](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/code/backend/src/caller_runtime/services/conversation_policy.py#L136-L139) and [the requirement](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/spec.md#functional-requirements).
Scope, premises and consequences: Transfers through Routing that reach the last steps of a request. Routing can only answer at step 7 or 8. The destination of a transfer stays stored after an answer. The next request starts with all handovers of Routing.

## Q8: Tests in the tasks

**Question:** May the tasks name the existing tests that have to change? (F4, MEDIUM, F6, LOW)

Why it matters: Without this, the checks of T002 and T003 fail, or tests change without your approval.

**Recommended:** Option A: The new texts are part of the design that you decided in Q1.

| Option | Description |
| --- | --- |
| A | Yes. T002 names the test of the descriptions, T003 the two tests of the instructions, and the unused shortcut goes. |
| B | No. Find a design that leaves these tests as they are. |

Depends on: none. Covers: [F4](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/tasks.md), [F6](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/tasks.md) and [the requirement](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/spec.md#functional-requirements).
Scope, premises and consequences: The wording of T002, T003 and the introduction of tasks.md. test_handover_rules.py checks the exact description of the entry agent. test_conversation.py checks the exact instructions after a handover. Only expected texts change. The checks of history, access and isolation stay.

## Blocked

None.

## Settled

- **Q1 and Q2:** A, by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241086938). The questions and answers of the first round, `R659-C1`,
  are in [its record](https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/questions.md).
- **Q3** (agent decision): the last part of the time is kept for the answer once a request has come back. Q5 refines it.

<details>
<summary>Record for the agent</summary>

```json
{
 "presentation": {
  "gate": "analyze",
  "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
  "presentation_id": "R659-A1",
  "ready_ids": [
   "Q4",
   "Q5",
   "Q6",
   "Q7",
   "Q8"
  ],
  "prior_ids": [
   "R659-C1"
  ]
 },
 "presented": {
  "Q4": {
   "gate": "analyze",
   "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
   "presentation_id": "R659-A1",
   "status": "ready"
  },
  "Q5": {
   "gate": "analyze",
   "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
   "presentation_id": "R659-A1",
   "status": "ready"
  },
  "Q6": {
   "gate": "analyze",
   "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
   "presentation_id": "R659-A1",
   "status": "ready"
  },
  "Q7": {
   "gate": "analyze",
   "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
   "presentation_id": "R659-A1",
   "status": "ready"
  },
  "Q8": {
   "gate": "analyze",
   "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
   "presentation_id": "R659-A1",
   "status": "ready"
  }
 },
 "choices": [
  {
   "feature": "659-return-to-own-team",
   "id": "Q4",
   "question": "When is the wider access reviewed, now that callers can reach more agents and their tools?",
   "decision": "enhanced-review",
   "scope": "The review of access that principle X requires for this change",
   "premises": [
    "Merging changes nothing in int, because its image tags are pinned",
    "One person uses int, with made-up data",
    "An independent review agent read the design and found the access checks sound"
   ],
   "consequences": "Decides who reviews the access and by when. The plan gets the threats, failures and cost in either case",
   "prerequisites": [],
   "options": {
    "A": "Defer it, as for #587: a review agent without a part in the design or the code checks the finished code before the image tags of int change. The review by people stays due before anybody else gets access, tracked in #297.",
    "B": "Another person reviews the design before you approve it."
   },
   "recommendation": "A",
   "rationale": "The change stays inactive until the image tags change and can be reverted.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/.specify/memory/constitution.md#x-specification-before-code"
   ],
   "findings": [
    {
     "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
     "pass": 1,
     "id": "F5",
     "severity": "CRITICAL",
     "location": "plan.md, Constitution Check; constitution X, Enhanced",
     "summary": "Callers reach more agents, so the Enhanced track applies. The plan has no row for it, and no review by the affected owner is recorded or deferred.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/plan.md"
    }
   ],
   "evidence": []
  },
  {
   "feature": "659-return-to-own-team",
   "id": "Q5",
   "question": "How do we make sure that a request that went back and forth still ends in an answer when time runs short?",
   "decision": "answer-cutoff",
   "scope": "Requests that return, or could return, to an agent that already had them, in text and voice",
   "premises": [
    "Q1: a caller must never hear an error because two agents passed the request on",
    "Agent decision Q3 keeps the last 40 % of the time for the answer once a request came back",
    "The time for a request can be configured and can be shorter near the end of a session"
   ],
   "consequences": "Refines Q3. A slow step in such a request can be stopped early",
   "prerequisites": [
    "Q1"
   ],
   "options": {
    "A": "From 40 % of the actual time left, a request can't go back to an agent that already had it. If it came back earlier, a model step that hasn't said anything is stopped at that point, and the agent has to answer. A running tool call isn't stopped.",
    "B": "Keep the plan, and replace the error with a fixed sentence if time still runs out.",
    "C": "Keep the plan and name the gap as a known limit."
   },
   "recommendation": "A",
   "rationale": "It closes the gap for slow model steps, and a request that is handed on only once keeps its tools. A very slow tool or model can still use up the time.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/spec.md#functional-requirements"
   ],
   "findings": [
    {
     "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
     "pass": 1,
     "id": "F1",
     "severity": "HIGH",
     "location": "conversation.py 1696-1721, 1835-1860, 2631-2666; research.md R5",
     "summary": "The time kept for the answer is checked only when a step starts. A slow step that started earlier can use it up, and the caller hears an error.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/code/backend/src/caller_runtime/services/conversation.py#L1696-L1721"
    }
   ],
   "evidence": []
  },
  {
   "feature": "659-return-to-own-team",
   "id": "Q6",
   "question": "What gives way if the way back makes a very large request exceed the input limit?",
   "decision": "input-limit-order",
   "scope": "Model requests close to the configured input limit",
   "premises": [
    "Today only the further agents that Routing is offered can be left out",
    "The way back adds up to about 1,000 characters, and the text about a request that was passed on comes on top"
   ],
   "consequences": "In this rare case an agent can't go back to its entry agent, although the issue says always",
   "prerequisites": [],
   "options": {
    "A": "First the added sentence in the description, then the way back itself. The log says when it was left out. The text about a request that was passed on is shortened to one fixed sentence.",
    "B": "Summarize the conversation earlier so that everything fits."
   },
   "recommendation": "A",
   "rationale": "What fits today still fits, without another model call while the caller waits.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/spec.md#functional-requirements"
   ],
   "findings": [
    {
     "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
     "pass": 1,
     "id": "F2",
     "severity": "HIGH",
     "location": "conversation.py 1405-1441; data-model.md, The way back",
     "summary": "The way back and the new text are never left out, so a request that just fits the input limit today can fail.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/code/backend/src/caller_runtime/services/conversation.py#L1405-L1441"
    }
   ],
   "evidence": []
  },
  {
   "feature": "659-return-to-own-team",
   "id": "Q7",
   "question": "What happens to an unfinished transfer when Routing has to answer in the last step?",
   "decision": "pending-transfer-end",
   "scope": "Transfers through Routing that reach the last steps of a request",
   "premises": [
    "Routing can only answer at step 7 or 8",
    "The destination of a transfer stays stored after an answer"
   ],
   "consequences": "The next request starts with all handovers of Routing",
   "prerequisites": [],
   "options": {
    "A": "It ends with that answer. If Routing asks a question earlier, the transfer goes on as today.",
    "B": "It stays, as today."
   },
   "recommendation": "A",
   "rationale": "The next question can then reach every community.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/spec.md#functional-requirements"
   ],
   "findings": [
    {
     "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
     "pass": 1,
     "id": "F3",
     "severity": "MEDIUM",
     "location": "conversation_policy.py 98-100, 136-139, 242; data-model.md, table of steps",
     "summary": "If Routing has to answer in the last step, the unfinished transfer stays and limits the next request to its community.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/code/backend/src/caller_runtime/services/conversation_policy.py#L136-L139"
    }
   ],
   "evidence": []
  },
  {
   "feature": "659-return-to-own-team",
   "id": "Q8",
   "question": "May the tasks name the existing tests that have to change?",
   "decision": "tests-in-tasks",
   "scope": "The wording of T002, T003 and the introduction of tasks.md",
   "premises": [
    "test_handover_rules.py checks the exact description of the entry agent",
    "test_conversation.py checks the exact instructions after a handover"
   ],
   "consequences": "Only expected texts change. The checks of history, access and isolation stay",
   "prerequisites": [],
   "options": {
    "A": "Yes. T002 names the test of the descriptions, T003 the two tests of the instructions, and the unused shortcut goes.",
    "B": "No. Find a design that leaves these tests as they are."
   },
   "recommendation": "A",
   "rationale": "The new texts are part of the design that you decided in Q1.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/spec.md#functional-requirements"
   ],
   "findings": [
    {
     "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
     "pass": 1,
     "id": "F4",
     "severity": "MEDIUM",
     "location": "tasks.md T002 and T003; test_handover_rules.py 222; test_conversation.py 959-965 and 1106",
     "summary": "Existing tests with exact texts have to change, but the tasks don't name them, so the checks of these commits would fail.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/tasks.md"
    },
    {
     "revision": "commit:08be631277d2bfdd76ca4d1ecbc62c0b02a01987",
     "pass": 1,
     "id": "F6",
     "severity": "LOW",
     "location": "tasks.md, introduction",
     "summary": "The shortcut <console> is defined and never used.",
     "source": "https://github.com/PerfectThymeTech/allegro/blob/08be631277d2bfdd76ca4d1ecbc62c0b02a01987/specs/659-return-to-own-team/tasks.md"
    }
   ],
   "evidence": []
  }
 ]
}
```

</details>
