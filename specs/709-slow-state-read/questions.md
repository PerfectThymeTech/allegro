---
feature: 709-slow-state-read
gate: analyze
round: 1
status: answered
presentation_id: S709B
---

# Open questions: analyze round 1

An independent check of the design found nine points. Seven are settled and corrected in the
documents. The other two are answered. There is no code yet.

Presentation ID: **S709B**. Answer with one comment on the pull request, for example
`@copilot S709B Q11: A, Q12: A`. To accept both recommendations, write
`@copilot S709B Q11: yes, Q12: yes`. Questions you leave out stay open.

### Analysis scan

```json
{"revision": "commit:f90a3235f967915dcb6a2715f977a7372f92f4b5", "pass": 1, "finding_ids": ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9"]}
```

## Ready

## Q11: Text conversation while the model is silent

**Question:** How should we resolve that a text conversation can stay open long after the 5 seconds are over if the model is silent at that moment? (F3, HIGH)

Why it matters: a text conversation only checks the stored state when something happens. If the store fails and the model then writes nothing, nobody notices the end. In a trial with a silent model, the call stayed open for 20 seconds, until the agent's time was over. The spec promises an end after 5 seconds, and an end at once after a confirmed refusal.

**Recommended:** Option A: it keeps the promise of the spec. In the trial the call ended after 5.0 seconds. Healthy conversations don't read the store more often.

| Option | Description |
| --- | --- |
| A | While a check is being repeated, its result also ends the waiting for the model. |
| B | Keep the plan. The call ends at its next check or when the agent's time is over, and the spec names this exception. |
| Short | Your own resolution (10 words or fewer) |

**Answered:** @marvinbuss chose A (the result of a repeat also ends the waiting for the model) in [this comment](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295871524).

Depends on: none. Covers: [FR-002, FR-003](spec.md#functional-requirements) and [SC-002](spec.md#success-criteria).
Scope: Text conversations while a check is being repeated. Consequences: With A, the text conversation gets a little more code and two more tests. With B, the spec changes, and a call without a valid slot can stay open for about 20 seconds.

## Q12: The reason when an agent is working

**Question:** How should we resolve that a call can lose the reason `authority_unavailable` if it ends while an agent is working? (F4, HIGH)

Why it matters: an agent's work and its tools turn every error into a general one, such as `work_unavailable`. If the 5 seconds end during this work, the browser gets the general error, and `test.slot` doesn't name `state_store`. The issue asks that such a call ends as `authority_unavailable` and that the log names the cause.

**Recommended:** Option A: the reason is then the same wherever the 5 seconds end. Other failures of an agent keep their message.

| Option | Description |
| --- | --- |
| A | If the 5 seconds are over, the agent's work also ends with `authority_unavailable`. |
| B | Keep the plan. Only the connection to the voice model keeps the reason, and the spec names this exception. The new log line still names the cause. |
| Short | Your own resolution (10 words or fewer) |

**Answered:** @marvinbuss chose A (the agent's work also ends with `authority_unavailable`) in [this comment](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295871524).

Depends on: none. Covers: [FR-002, FR-005](spec.md#functional-requirements).
Scope: Voice calls, text conversations and simulated callers that end while an agent works. Consequences: With A, the plan and T002 also name `services/conversation.py`. With B, the spec changes, and some ended calls show a general error.

## Blocked

None.

## Settled

Your answers from the [first round](https://github.com/PerfectThymeTech/allegro/blob/92c09fbde5cdeb0aa4a62608c34239a599b19c62/specs/709-slow-state-read/questions.md):

- Q1: an agent's own failed check is repeated within the time it already has ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104)).
- Q2: no answer from the sign-in service counts like a slow store ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104)).
- Q3: the 5 seconds count from the start of the first bad check ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104)).

Agent decisions. You can overturn them when you approve the design:

- Q4: every failed read that wasn't slow counts as refused by the store.
- Q5 (F1, MEDIUM): if reads overlap, the one that began last counts.
- Q6 (F2, MEDIUM): a successful check by any part of the call ends the repeat.
- Q7 (F5 and F6, MEDIUM): each disturbance writes exactly one log line with the ID of the call, also if the call ends at the same moment.
- Q8 (F7, MEDIUM): the documents now say that a voice call that ends this way gives the browser another existing reason.
- Q9 (F8, MEDIUM): an interruption during a disturbance has the same effect as at any other time.
- Q10 (F9, MEDIUM): the tests of the 5 seconds cover voice, text and the simulated caller.

The reasons are in the [ledger](gates.md#history).

## Record of this list

```json
{"gate": "analyze", "revision": "commit:f90a3235f967915dcb6a2715f977a7372f92f4b5", "presentation_id": "S709B", "ready_ids": ["Q11", "Q12"], "prior_ids": ["S709A"]}
```
