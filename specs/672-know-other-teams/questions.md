---
feature: 672-know-other-teams
gate: analyze
round: 3
status: open
presentation_id: K672-3
---

# Open question: analyze pass 4

Answer in one pull request comment, for example `@copilot K672-3 Q16: yes`. `yes` takes the recommendation.

Your answers to Q12 to Q14 are in the design, and the check confirms them. It found one new HIGH point, which I may not
settle myself. The approval to implement follows as a separate question.

"Team" means a community in Agent Studio. The design is [`1b041326`](https://github.com/PerfectThymeTech/allegro/blob/1b0413267ce3cc96fc8a5af93bdcea49920c988b/specs/672-know-other-teams/plan.md).

## Ready

## Q16: Connection in the tests

**Question:** On which connections do we test that both teams learn about each other through Routing? (F6, HIGH)

Why it matters: The spec expects the handover to Routing for all 4 agents of R16. But the test graph that I took for R16 connects Billing directly to Technical Support. The 2 agents of Billing then get a direct handover and none to Routing, so 4 of the 8 cases can't pass. I ran the present code on this graph, and it confirms this. I can't see whether R16 in `int` has this connection.

**Recommended:** Option A: test it without the connection. The issue asks for a test for each team without a connection to the others, and this holds whatever R16 looks like in `int`. The product stays the same, only the test and two sentences of the spec change.

| Option | Description |
| --- | --- |
| A | Test it without the connection between the teams: 4 agents, in text and voice, 8 cases. The case of Tech Desk also runs with the connection, as in the reported call. T002 tests the text for connected teams. |
| B | Keep the connection. The 2 agents of Technical Support are tested for Routing, and the 2 of Billing for their direct handover to Tech Desk. No test then shows Billing without a connection. |
| Short | Your own resolution, up to 10 words |

Depends on: none. Covers: [F6: spec.md, SC-002](https://github.com/PerfectThymeTech/allegro/blob/1b0413267ce3cc96fc8a5af93bdcea49920c988b/specs/672-know-other-teams/spec.md#measurable-outcomes).

## Settled

- Your answers to Q12 to Q14 (K672-2) are in [the questions of pass 2](https://github.com/PerfectThymeTech/allegro/blob/8124e8b4c5286342c7945967210c96963390178d/specs/672-know-other-teams/questions.md) and in the spec. F2, F3 and F5 are
  resolved.
- F7 (MEDIUM), a connected team that isn't routable: it keeps its direct handover, as today, and gets the new text
  (agent decision Q15).

## Presentation record

For the agent that applies the answer:

```json
{"gate": "analyze", "revision": "commit:1b0413267ce3cc96fc8a5af93bdcea49920c988b", "presentation_id": "K672-3", "ready_ids": ["Q16"], "prior_ids": ["K672-1", "K672-2"]}
```

### Analysis scan

```json
{"revision": "commit:1b0413267ce3cc96fc8a5af93bdcea49920c988b", "pass": 4, "finding_ids": ["F6"]}
```

```json
[
 {
  "feature": "672-know-other-teams",
  "id": "Q16",
  "decision": "test-connections",
  "question": "On which connections do we test that both teams learn about each other through Routing?",
  "scope": "US1 scenario 3, SC-002 and T001; tests only",
  "premises": [
   "The graph of the tests of #659 connects Billing directly to Technical Support.",
   "An agent isn't offered Routing if its team is connected to every other team.",
   "R16 isn't in the repository, so its real connections are unknown here.",
   "The issue asks for a test for each team without a connection to the others."
  ],
  "consequences": "Decides which cases prove SC-002. The behavior of the product is the same with both options.",
  "prerequisites": [],
  "options": {
   "A": "Test it without the connection between the teams: 4 agents, in text and voice, 8 cases. The case of Tech Desk also runs with the connection, as in the reported call. T002 tests the text for connected teams.",
   "B": "Keep the connection. The 2 agents of Technical Support are tested for Routing, and the 2 of Billing for their direct handover to Tech Desk. No test then shows Billing without a connection.",
   "Short": "Your own resolution, up to 10 words"
  },
  "recommendation": "A",
  "rationale": "test it without the connection. The issue asks for a test for each team without a connection to the others, and this holds whatever R16 looks like in `int`. The product stays the same, only the test and two sentences of the spec change.",
  "requirements": [
   "https://github.com/PerfectThymeTech/allegro/blob/1b0413267ce3cc96fc8a5af93bdcea49920c988b/specs/672-know-other-teams/spec.md#measurable-outcomes"
  ],
  "findings": [
   {
    "revision": "commit:1b0413267ce3cc96fc8a5af93bdcea49920c988b",
    "pass": 4,
    "id": "F6",
    "severity": "HIGH",
    "location": "spec.md, US1 scenario 3 and SC-002; tasks.md, T001",
    "summary": "The spec expects the handover to Routing for all 4 agents, but both agents of Billing have a direct connection in the named graph and get no handover to Routing.",
    "source": "https://github.com/PerfectThymeTech/allegro/blob/1b0413267ce3cc96fc8a5af93bdcea49920c988b/specs/672-know-other-teams/spec.md#measurable-outcomes"
   }
  ],
  "evidence": [],
  "escalation": "HIGH findings are decided by a person.",
  "presented": {
   "gate": "analyze",
   "revision": "commit:1b0413267ce3cc96fc8a5af93bdcea49920c988b",
   "presentation_id": "K672-3",
   "status": "ready"
  }
 }
]
```
