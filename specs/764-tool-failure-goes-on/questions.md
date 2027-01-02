---
feature: 764-tool-failure-goes-on
gate: clarify
round: 1
status: answered
presentation_id: P764C1
---

# Open questions: clarify round 1

Answered by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/776#issuecomment-8312193895):
Q1: A, Q2: A, Q3: A. The answers are in the [spec](spec.md#clarifications).

Presentation ID: **P764C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all three recommendations:

`@copilot P764C1 Q1: yes, Q2: yes, Q3: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: Time for the answer

**Question:** How many seconds should always stay free for the agent's answer, even if its tools then get less than 15 seconds?

Why it matters: A text answer has only 20 seconds in total. If the tools use 15 of them, the agent has at most 5 left, and the time it needed before the first call is missing from those. If nothing stays free, the answer can come too late and the conversation ends after all.

**Recommended:** Option A: It leaves a whole step for the answer, and a single slow tool usually still gets its 10 seconds. I haven't measured how long an answer takes.

| Option | Description |
| --- | --- |
| A | 5 seconds. In a text answer, tools stop at the latest after second 15. In a voice answer with 30 seconds, they usually get the full 15. |
| B | 3 seconds. Slow tools get a little more time, but the answer comes too late more often. |
| C | 8 seconds. The answer is safer, but in text a single slow tool may get less than its 10 seconds. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-006 in the [spec](spec.md).

## Q2: Which failures count

**Question:** Should the conversation also go on when a call was refused or the agent used unusable inputs, for every kind of tool?

Why it matters: The issue names tools that are down, slow or answer with an error. Two similar cases also end the conversation today: a refused call of a tool that doesn't come from the console, and inputs that can't be used at all.

**Recommended:** Option A: The caller would be cut off in the same way, and the issue says that a tool that fails never ends the conversation. Refused calls stay refused.

| Option | Description |
| --- | --- |
| A | Yes. Every failed call is told to the agent. Only the cases that the issue names still end the work: the time limit of the whole answer, a stop, an interruption and the end of the session. |
| B | No. Only a tool that gave no answer is covered. The other two cases end the conversation as today. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-001 in the [spec](spec.md).

## Q3: Reading after an unclear change

**Question:** If it isn't clear whether a change worked, may the agent still use tools that only read in the same conversation?

Why it matters: Today one unknown outcome blocks every tool until the conversation ends. The issue keeps this rule for tools that change something, but doesn't say whether reading stays blocked too. No such tool exists before #170.

**Recommended:** Option A: It keeps today's protection and the change small. Issue 170 can decide on option B when the first such tool exists.

| Option | Description |
| --- | --- |
| A | No. All tools stay blocked in this conversation, as today. The agent says so and helps without tools. |
| B | Yes. Only tools that change something stay blocked. The agent could even look up whether the change worked. The store then has to keep an open attempt next to new ones, which is a larger change. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-005 in the [spec](spec.md).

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
  "revision": "commit:75e408134fa0a758259c0ce166f3947bdc32170d",
  "presentation_id": "P764C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "764-tool-failure-goes-on",
   "id": "Q1",
   "question": "How many seconds should always stay free for the agent's answer, even if its tools then get less than 15 seconds?",
   "decision": "answer-reserve",
   "scope": "FR-006",
   "premises": [
    "A text answer has 20 seconds in total, a voice answer 30 seconds by default.",
    "The agent also needs time before its first tool call."
   ],
   "consequences": "A text answer has only 20 seconds in total. If the tools use 15 of them, the agent has at most 5 left, and the time it needed before the first call is missing from those. If nothing stays free, the answer can come too late and the conversation ends after all.",
   "prerequisites": [],
   "options": {
    "A": "5 seconds. In a text answer, tools stop at the latest after second 15. In a voice answer with 30 seconds, they usually get the full 15.",
    "B": "3 seconds. Slow tools get a little more time, but the answer comes too late more often.",
    "C": "8 seconds. The answer is safer, but in text a single slow tool may get less than its 10 seconds.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It leaves a whole step for the answer, and a single slow tool usually still gets its 10 seconds. I haven't measured how long an answer takes.",
   "requirements": [
    "specs/764-tool-failure-goes-on/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:75e408134fa0a758259c0ce166f3947bdc32170d",
    "presentation_id": "P764C1",
    "status": "ready"
   }
  },
  {
   "feature": "764-tool-failure-goes-on",
   "id": "Q2",
   "question": "Should the conversation also go on when a call was refused or the agent used unusable inputs, for every kind of tool?",
   "decision": "failure-kinds",
   "scope": "FR-001",
   "premises": [
    "Today the agent hears of a refused call only for tools from the console.",
    "Inputs that are no valid object or are too long end the conversation for every tool."
   ],
   "consequences": "The issue names tools that are down, slow or answer with an error. Two similar cases also end the conversation today: a refused call of a tool that doesn't come from the console, and inputs that can't be used at all.",
   "prerequisites": [],
   "options": {
    "A": "Yes. Every failed call is told to the agent. Only the cases that the issue names still end the work: the time limit of the whole answer, a stop, an interruption and the end of the session.",
    "B": "No. Only a tool that gave no answer is covered. The other two cases end the conversation as today.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "The caller would be cut off in the same way, and the issue says that a tool that fails never ends the conversation. Refused calls stay refused.",
   "requirements": [
    "specs/764-tool-failure-goes-on/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:75e408134fa0a758259c0ce166f3947bdc32170d",
    "presentation_id": "P764C1",
    "status": "ready"
   }
  },
  {
   "feature": "764-tool-failure-goes-on",
   "id": "Q3",
   "question": "If it isn't clear whether a change worked, may the agent still use tools that only read in the same conversation?",
   "decision": "reads-after-unknown-change",
   "scope": "FR-005",
   "premises": [
    "One open attempt blocks all tools of the conversation today.",
    "Tools that change something are refused until issue 170."
   ],
   "consequences": "Today one unknown outcome blocks every tool until the conversation ends. The issue keeps this rule for tools that change something, but doesn't say whether reading stays blocked too. No such tool exists before #170.",
   "prerequisites": [],
   "options": {
    "A": "No. All tools stay blocked in this conversation, as today. The agent says so and helps without tools.",
    "B": "Yes. Only tools that change something stay blocked. The agent could even look up whether the change worked. The store then has to keep an open attempt next to new ones, which is a larger change.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It keeps today's protection and the change small. Issue 170 can decide on option B when the first such tool exists.",
   "requirements": [
    "specs/764-tool-failure-goes-on/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:75e408134fa0a758259c0ce166f3947bdc32170d",
    "presentation_id": "P764C1",
    "status": "ready"
   }
  }
 ]
}
```
