---
feature: 709-slow-state-read
gate: analyze
round: 2
status: answered
presentation_id: S709C
---

# Open questions: analyze round 2

**Answered:** [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8296216055) chose A for Q13.

Your answers to Q11 and Q12 and your rule for a fresh state are in the documents. The second
check of the design found one more point. There is no code yet.

Presentation ID: **S709C**. Answer with one comment on the pull request, for example
`@copilot S709C Q13: A`.

### Analysis scan

```json
{"revision": "commit:2fe2f2115652477c91b38e03d51475f582929e04", "pass": 2, "finding_ids": ["F10"]}
```

## Ready

## Q13: A refusal that arrives late

**Question:** How should we resolve that a call can overlook a confirmed refusal if the read that reports it began before another read but answers after it? (F10, HIGH, reappeared after remediation)

Why it matters: two reads of the stored state can overlap. My own correction Q5 says that the read that began last counts. An earlier read can still be the one that sees that the slot was released. The plan would ignore its answer, and the call would go on until the next check: about a second in a voice call, longer in a text conversation with a silent model. The spec says that a confirmed refusal ends the call at once.

**Recommended:** Option A: a slot that was released, fenced or taken over never comes back to the same call, so this answer is right whenever it arrives. The exception for reads from before the call prevents a wrong end. This is checked against the code, but not tried.

| Option | Description |
| --- | --- |
| A | "Released, fenced or with another owner" always ends the call, whichever read reports it, if that read began while the call was running. For everything else, the newest state counts. |
| B | Keep the plan. The next check ends the call, and the spec names this short delay as an exception. |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: [FR-003](spec.md#functional-requirements) and [SC-003](spec.md#success-criteria).
Scope: All running calls while two reads overlap. Consequences: With A, the plan, the contract and the research change, and T003 gets three more cases: a late refusal, a read from before the call, and an older answer after an interruption. With B, the spec changes. Neither adds a read.

## Blocked

None.

## Settled

Your answers:

- Q1: an agent's own failed check is repeated within the time it already has ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104)).
- Q2: no answer from the sign-in service counts like a slow store ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104)).
- Q3: the 5 seconds count from the start of the first bad check ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104)).
- Q11: the result of a repeat also ends the waiting for a silent model ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295871524)).
- Q12: the reason is `authority_unavailable` also while an agent works ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295871524)).
- Your change: a state less than half a second old is enough before a tool and before a request to the model, if no check is being repeated ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295871524)).

The full text of Q11 and Q12 is in the [first round](https://github.com/PerfectThymeTech/allegro/blob/2fe2f2115652477c91b38e03d51475f582929e04/specs/709-slow-state-read/questions.md).

Agent decisions. You can overturn them when you approve the design:

- Q4: every failed read that wasn't slow counts as refused by the store.
- Q5 (F1, MEDIUM): if reads overlap, the one that began last counts. Q13 asks about its gap.
- Q6 (F2, MEDIUM): a successful check by any part of the call ends the repeat.
- Q7 (F5 and F6, MEDIUM): each disturbance writes exactly one log line with the ID of the call, also if the call ends at the same moment.
- Q8 (F7, MEDIUM): the documents now say that a voice call that ends this way gives the browser another existing reason.
- Q9 (F8, MEDIUM): an interruption during a disturbance has the same effect as at any other time.
- Q10 (F9, MEDIUM): the tests of the 5 seconds cover voice, text and the simulated caller.

The reasons are in the [ledger](gates.md#history).

## Record of this list

```json
{"gate": "analyze", "revision": "commit:2fe2f2115652477c91b38e03d51475f582929e04", "presentation_id": "S709C", "ready_ids": ["Q13"], "prior_ids": ["S709A", "S709B"]}
```
