---
feature: 617-same-commit-rollback
gate: clarify
round: 1
status: answered
presentation_id: P617C1
---

# Open questions: clarify round 1

Presentation ID: **P617C1**

Answer on the pull request with one comment that starts with `@copilot`. To accept the recommendation:

`@copilot P617C1 Q1: yes`

You can also name a letter, for example `@copilot P617C1 Q1: B`. The answer doesn't approve the implementation; that is a separate question after the plan.

```json
{"presentation": {"gate": "clarify", "revision": "commit:98e12f7e61c7dc225bdd1a03908f0ea0e4cf0e45", "presentation_id": "P617C1", "ready_ids": ["Q1"], "prior_ids": []}}
```

## Ready

## Q1: Sentences that contradict the rule

**Question:** What should happen to the three sentences that still treat the two apps separately when going back? (FR-004)

Why it matters: With the new rule at the top, the guide would contradict itself in two places, and somebody in a hurry could still put back only the runtime.

The sentences are:

1. *Roll back*, recorded calls (#549): "Then deploy the runtime first and the console second."
2. *Roll back*, Speech and tone judge (#373): "The runtime image can go back at any time: the judge's results then become **Error**."
3. `docs/runbooks/recordings.md`, which is outside your limit of two runbooks: "The [way back](../../docs/runbooks/image-publishing.md#roll-back) is the other way round." It points to sentence 1.

**Recommended:** Option A: The rule then holds without exceptions, and no link leads to an order that is gone. It needs one sentence in a third guide.

| Option | Description |
| --- | --- |
| A | Remove 1 and 2, and correct 3 so that it says both apps go back together. The rest of the two paragraphs stays |
| B | Remove 1 and 2, but leave `recordings.md` alone. Your limit holds exactly, and sentence 3 is wrong until somebody corrects it |
| C | Keep all three as exceptions to the rule. Going back past #549 then still takes two deployments |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements), [SC-003](spec.md#measurable-outcomes).
Scope, premises and consequences: Only text changes. With A and B, both apps change in one deployment but not in the same second, so a status page or a voice test can fail for that moment. The warnings to end or cancel recorded calls and to switch evaluation off first stay with every option. The older orders in `configuration.md` and `scaling.md`, for going back past features 006 to 008, also stay.

## Blocked

None.

## Settled

- Q1: A, by @marvinbuss: https://github.com/PerfectThymeTech/allegro/pull/626#issuecomment-8218719428. Covers FR-004, FR-008 and SC-003.
