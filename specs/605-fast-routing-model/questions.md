---
feature: 605-fast-routing-model
gate: analyze
round: 3
status: answered
presentation_id: P605A3
---

# Open question: analyze round 3

The plan and the tasks are written. Checking them left one decision for you. Approving the implementation is a separate
question after this one.

Presentation ID: **P605A3**

Answer in one pull request comment. To accept the recommendation:

`@copilot P605A3 Q7: A`

### Analysis scan

```json
{"revision": "commit:eb24d9afbc3e23a76445c843b95a0ffbb02b5533", "pass": 3, "finding_ids": ["F7"]}
```

## Ready

## Q7: Waiting for the open connection

**Question:** Should a request that directly follows another one wait briefly for the open connection? (F7, HIGH)

Why it matters: Today the client keeps no connection open, so this part needs work. A connection can be used again only after the whole answer was read, and in a handover the next request starts at once. The plan lets it open a second connection, but SC-003 allows only one in five turns. This finding came back after my own fix (Q6).

A trial with a local server and five requests in a row shows the difference. How quickly the real service ends an answer, and how long a new connection to it takes, isn't measured yet.

| The answer ends after | Connections without a wait | Connections with a wait of up to 50 ms |
| --- | --- | --- |
| 0 ms | 1 | 1 |
| 5 ms | 4 | 1, waited 5 ms |
| 50 ms | 5 | 1, waited 50 ms |
| 500 ms | 5 | 5, waited 50 ms each time |

**Recommended:** Option A: a handover is where the issue wants to save time, and reusing the connection there costs at most 50 ms. It keeps SC-003 as it is. If the service ends its answers slowly, each such request loses up to 50 ms and still opens a new connection.

| Option | Description |
| --- | --- |
| A | The next request waits up to 50 ms for the open connection, and only then opens another one. SC-003 stays as it is. |
| B | The next request never waits and may open another connection. SC-003 then counts only turns without a handover or a tool. |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: FR-014 and SC-003 in the [spec](spec.md#measurable-outcomes); F7 (HIGH) in [Open connections](plan.md#open-connections-us3) of the plan.
Scope, premises and consequences: A request of a conversation that starts right after the previous answer, as in a handover or after a tool. A connection is free only after the whole answer was read. In a local trial, an answer that ended 5 ms late led to 4 connections without a wait and to 1 with it. Agent decision Q6 chose not to wait. Decides whether a handover uses the open connection, and whether SC-003 stays as it is.

## Blocked

None.

## Settled

- Q7: A, by @marvinbuss in [the reply](https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8229803291).
- Q1, Q2 and Q3: A, by @marvinbuss in [the reply](https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8229318517). The full list is in [round 1](https://github.com/PerfectThymeTech/allegro/blob/f33f458a2383944e08b28534ff3a2a1f7abf76bb/specs/605-fast-routing-model/questions.md).
- Q4, Q5 and Q6 are agent decisions in the [ledger](gates.md). You confirm or overturn them with the approval. Q7 decides again about the connection part of Q6.

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "analyze",
  "revision": "commit:eb24d9afbc3e23a76445c843b95a0ffbb02b5533",
  "presentation_id": "P605A3",
  "ready_ids": [
   "Q7"
  ],
  "prior_ids": [
   "P605C1"
  ]
 },
 "choices": [
  {
   "feature": "605-fast-routing-model",
   "id": "Q7",
   "question": "Should a request that directly follows another one wait briefly for the open connection?",
   "decision": "wait-for-connection",
   "scope": "A request of a conversation that starts right after the previous answer, as in a handover or after a tool.",
   "premises": [
    "A connection is free only after the whole answer was read.",
    "In a local trial, an answer that ended 5 ms late led to 4 connections without a wait and to 1 with it.",
    "Agent decision Q6 chose not to wait."
   ],
   "consequences": "Decides whether a handover uses the open connection, and whether SC-003 stays as it is.",
   "prerequisites": [],
   "options": {
    "A": "The next request waits up to 50 ms for the open connection, and only then opens another one. SC-003 stays as it is.",
    "B": "The next request never waits and may open another connection. SC-003 then counts only turns without a handover or a tool.",
    "Short": "Your own resolution (10 words or fewer)"
   },
   "recommendation": "A",
   "rationale": "Option A: a handover is where the issue wants to save time, and reusing the connection there costs at most 50 ms. It keeps SC-003 as it is. If the service ends its answers slowly, each such request loses up to 50 ms and still opens a new connection.",
   "requirements": [
    "spec.md#functional-requirements",
    "spec.md#measurable-outcomes"
   ],
   "findings": [
    {
     "revision": "commit:eb24d9afbc3e23a76445c843b95a0ffbb02b5533",
     "pass": 3,
     "id": "F7",
     "severity": "HIGH",
     "location": "plan.md, Open connections (US3); spec.md, SC-003",
     "summary": "The plan accepts a second connection in a handover, but SC-003 allows one in five turns",
     "source": "plan.md#open-connections-us3"
    }
   ],
   "evidence": [],
   "escalation": "The finding came back after the fix of Q6 and concerns a success criterion.",
   "presented": {
    "gate": "analyze",
    "revision": "commit:eb24d9afbc3e23a76445c843b95a0ffbb02b5533",
    "presentation_id": "P605A3",
    "status": "ready"
   }
  }
 ]
}
```
