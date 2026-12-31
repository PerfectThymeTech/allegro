---
feature: 659-return-to-own-team
gate: clarify
round: 1
status: answered
presentation_id: R659-C1
---

# Open questions: clarify round 1

Both questions are answered. The answers are in the [spec](spec.md#clarifications).

## Ready

None.

## Blocked

None.

## Settled

- **Q1:** A, by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241086938), for the spec at revision `0b57e13`. He added that the
  instruction applies to text and voice, and that a caller must never hear an error because two agents passed
  the request on: at the limit, the agent that has the request says what it can't do and what it can.
  Covers FR-004, FR-005 and FR-010.
- **Q2:** A, by @marvinbuss in [the same comment](https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241086938), for the same revision. Only the way back is new.
  Covers FR-004.

- **Q3** (agent decision, after round 1): once a request has come back to an agent that already had it, the
  last part of its time is kept for the answer. It follows from the answer to Q1 and takes no time from
  other requests. Covers FR-010.

These points follow from the issue. @marvinbuss confirmed them in the same comment:

- **A missing arrow no longer keeps an agent away from its entry agent.** That holds for every
  community, also one that isn't routable, and from the deployment on also for R16.
- **Handovers tab** (agent decision, visual): a locked row names the entry agent and says why it is
  there. If an arrow leads to it, only that arrow's row is shown. The graph stays as it is.

### As presented

#### Q1: No passing back and forth

**Question:** What stops two agents of a community from passing the same request back and forth? (FR-004 and FR-005)

Why it matters: With the way back, two agents can hand a request to each other for the first time without an arrow in both directions. At the limit the caller gets an error instead of an answer.

**Recommended:** Option A: the caller hears a clear answer, and a request with two parts can still return to the first agent. With B, a caller who asks about an invoice and an order in one sentence could get stuck after the first part.

| Option | Description |
| --- | --- |
| A | The agents are told not to hand a request back to an agent that couldn't help with it, but to say that they can't help. The existing limits stay as the safety net. |
| B | The service blocks it: while one request is worked on, an agent that already had it isn't offered again. |
| C | Only the existing limits, without a new instruction. |

Depends on: none. Covers: [FR-004 and FR-005](https://github.com/PerfectThymeTech/allegro/blob/0b57e13f21bd42d284d38cc29d352e6f57770555/specs/659-return-to-own-team/spec.md#functional-requirements).
Scope, premises and consequences: Handovers inside one community while one request is worked on, in text and voice. Today a request ends after 8 steps or at its time limit. The entry agent is told to hand a request on when another agent fits better. A caller can ask for two things in one request. Decides what a caller hears when no agent of the community can help, and whether a request with two parts can return.

#### Q2: Reach of the entry agent

**Question:** Should the entry agent also reach agents of its own community to which no arrow leads? (FR-004)

Why it matters: If neither Order Status nor Billing Desk has an arrow to a third agent of the team, a caller who is talking to them can't reach it. It may be missing in your configuration without anybody noticing.

**Recommended:** Option A: it matches the suggested solution (the entry agent hands on "as it does today") and lifts only the restriction that caused the fault. B goes further in the direction of the expected behavior, but arrows from an entry agent would then no longer limit anything.

| Option | Description |
| --- | --- |
| A | No. Only the way back is new. From there the entry agent answers or hands on along its arrows, as today. |
| B | Yes. The entry agent always reaches every enabled agent of its community, without arrows. |

Depends on: none. Covers: [FR-004](https://github.com/PerfectThymeTech/allegro/blob/0b57e13f21bd42d284d38cc29d352e6f57770555/specs/659-return-to-own-team/spec.md#functional-requirements).
Scope, premises and consequences: Handovers from an entry agent to the other enabled agents of its community. Today an entry agent reaches its colleagues only along arrows. Routing already reaches every enabled agent of the communities that it leads to, but it is never offered to an agent for its own community. Decides whether a caller inside a community can reach a colleague that no arrow leads to.

<details>
<summary>Record for the agent</summary>

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:0b57e13f21bd42d284d38cc29d352e6f57770555",
  "presentation_id": "R659-C1",
  "ready_ids": [
   "Q1",
   "Q2"
  ],
  "prior_ids": []
 },
 "presented": {
  "Q1": {
   "gate": "clarify",
   "revision": "commit:0b57e13f21bd42d284d38cc29d352e6f57770555",
   "presentation_id": "R659-C1",
   "status": "ready"
  },
  "Q2": {
   "gate": "clarify",
   "revision": "commit:0b57e13f21bd42d284d38cc29d352e6f57770555",
   "presentation_id": "R659-C1",
   "status": "ready"
  }
 },
 "choices": [
  {
   "feature": "659-return-to-own-team",
   "id": "Q1",
   "question": "What stops two agents of a community from passing the same request back and forth?",
   "decision": "loop-prevention",
   "scope": "Handovers inside one community while one request is worked on, in text and voice",
   "premises": [
    "Today a request ends after 8 steps or at its time limit",
    "The entry agent is told to hand a request on when another agent fits better",
    "A caller can ask for two things in one request"
   ],
   "consequences": "Decides what a caller hears when no agent of the community can help, and whether a request with two parts can return",
   "prerequisites": [],
   "options": {
    "A": "The agents are told not to hand a request back to an agent that couldn't help with it, but to say that they can't help. The existing limits stay as the safety net.",
    "B": "The service blocks it: while one request is worked on, an agent that already had it isn't offered again.",
    "C": "Only the existing limits, without a new instruction."
   },
   "recommendation": "A",
   "rationale": "The caller hears a clear answer, and a request with two parts can still return to the first agent.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/0b57e13f21bd42d284d38cc29d352e6f57770555/specs/659-return-to-own-team/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": []
  },
  {
   "feature": "659-return-to-own-team",
   "id": "Q2",
   "question": "Should the entry agent also reach agents of its own community to which no arrow leads?",
   "decision": "entry-agent-reach",
   "scope": "Handovers from an entry agent to the other enabled agents of its community",
   "premises": [
    "Today an entry agent reaches its colleagues only along arrows",
    "Routing already reaches every enabled agent of the communities that it leads to, but it is never offered to an agent for its own community"
   ],
   "consequences": "Decides whether a caller inside a community can reach a colleague that no arrow leads to",
   "prerequisites": [],
   "options": {
    "A": "No. Only the way back is new. From there the entry agent answers or hands on along its arrows, as today.",
    "B": "Yes. The entry agent always reaches every enabled agent of its community, without arrows."
   },
   "recommendation": "A",
   "rationale": "It matches the suggested solution of the issue and lifts only the restriction that caused the fault.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/0b57e13f21bd42d284d38cc29d352e6f57770555/specs/659-return-to-own-team/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": []
  }
 ]
}
```

</details>
