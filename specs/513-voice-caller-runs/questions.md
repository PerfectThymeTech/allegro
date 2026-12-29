---
feature: 513-voice-caller-runs
gate: analyze
round: 2
status: open
presentation_id: P513-3
---

# Open questions: analyze round 2

Your answers are in the design. The check of the design then found one more gap in **Cancel run**, which needs
your decision before I can ask for the approval to implement. Answer it in one pull request comment, for example
`@copilot P513-3 Q13: A`. `yes` accepts the recommendation.

It is about the [design at 2f547d7](https://github.com/PerfectThymeTech/allegro/tree/2f547d70425649781fdfd6ccbc43b50531c5bb84/specs/513-voice-caller-runs).
The approval is a separate question afterwards.

### Analysis scan

```json
{"revision": "commit:2f547d70425649781fdfd6ccbc43b50531c5bb84", "pass": 3, "finding_ids": ["F9", "F10"]}
```

```json
{"presentation": {"gate": "analyze", "revision": "commit:2f547d70425649781fdfd6ccbc43b50531c5bb84", "presentation_id": "P513-3", "ready_ids": ["Q13"], "prior_ids": ["P513-1", "P513-2"]}}
```

## Ready

## Q13: Cancel run between two calls

**Question:** What should "Cancel run" do when the next call is just starting, or when the cancel can't be stored in time? (F9 and F10, HIGH)

Why it matters: The design ends a call that is already open. It doesn't cover a cancel that arrives between two calls, so the next customer call could still begin. It also doesn't say what a call does when the page gives up on the cancel after 10 seconds. If this were missed, the call could wait forever and keep its two places.

**Recommended:** Option A: no call begins after a cancel, and the page never claims more than what is stored.

| Option | Description |
| --- | --- |
| A | From that moment, the app starts no further call of this run and ends one that is still connecting. If the cancel can't be stored within 10 seconds, the page says that it failed, as today, and the run goes on |
| B | Like A, but the app keeps trying to store the cancel after the page has given up. The run surely stops, but the page needs a new text for this |
| C | Only a call that is already open ends at once. One that is just starting is made and ends once the cancel is stored |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: [FR-008 and FR-009](spec.md#functional-requirements), [SC-003](spec.md#measurable-outcomes); F9 HIGH and F10 HIGH ([plan](https://github.com/PerfectThymeTech/allegro/blob/2f547d70425649781fdfd6ccbc43b50531c5bb84/specs/513-voice-caller-runs/plan.md#endings-of-a-call)).
Scope, premises and consequences: Cancelling a run in the same instance of the app. It completes your answer to Q7, that the cancel reaches the call directly. With every option, the call that was ended gives its places back, also when the cancel is broken off. FR-008, the plan and the tests of T001 then say it. The number of tasks stays at three. B replaces the agent decision Q12.

## Settled

- Q1 and Q2: only runs of the Quality page make calls, at most 20 ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8167717297)).
- Q3: judges that need the trace are "Not applicable" for a call, and the question before the start names voice callers without a verdict ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168529728)).
- Q4: an independent review agent reads the finished code before calls in a run go to `int` ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168529728)).
- Q5: four of the five conversations are allowed for a moment, only during a deployment ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168529728)).
- Q7: the cancel reaches the call directly inside the app, and the stored run stays the way for another instance ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168529728)).

Agent decisions, which your approval will confirm later: Q6, Q8, Q9, Q10, Q11, Q12 and the visual one. They are in the [ledger](gates.md#history).
