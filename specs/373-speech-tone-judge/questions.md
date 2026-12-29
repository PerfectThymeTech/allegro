---
feature: 373-speech-tone-judge
gate: clarify
round: 1
status: answered
presentation_id: P373-1
---

# Open questions: clarify round 1

Two decisions need a person. Answer both in one comment on the pull request that starts with
`@copilot` and names the list **P373-1**, for example:

`@copilot P373-1 Q1: A, Q2: yes`

`yes` accepts the recommendation. An answer in your own words may have up to five words. A question
that you leave out stays open.

```json
{"presentation": {"gate": "clarify", "revision": "commit:3c08617d1c09ca0419f55f52039aa68b8f80e8d3", "presentation_id": "P373-1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}}
```

## Ready

## Q1: Sound that waits too long

**Question:** How long may the sound of a call wait in memory when the speech model is busy or away? (FR-009)

Why it matters: Nothing is stored, so sound that is dropped can never be judged. A call of 10 minutes needs about 29 MB. If a run made its 20 longest calls while the model is away, all of them would need about 580 MB, more than half of the memory the console has in `int`.

**Recommended:** Option A: Two or three long calls wait at most, the run isn't slowed down, and a missing score of an advisory judge blocks nothing.

| Option | Description |
| --- | --- |
| A | 10 minutes after the call has ended. Then the result is Error with the reason, and the sound is dropped |
| B | One hour, as other judges wait today. The next call of the run starts only when at most two sounds wait, so a run can take much longer |
| C | Not at all: if the model doesn't answer right after the call, the result is Error. Least memory, but a short busy moment already costs the score |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-009](spec.md#functional-requirements), [FR-008](spec.md#functional-requirements), [SC-003](spec.md#measurable-outcomes).
Scope, premises and consequences: Finished voice calls of a run that wait for this judge. The sound is only in memory. A run makes its calls one after another. The judge never counts for the release gate. With every option, a restart of the app also ends in Error, because the sound is gone. The page names the reason, and nothing is asked again later.

## Q2: Security and privacy review

**Question:** Who reviews security and privacy of this judge, and when? (FR-012)

Why it matters: Sound goes to another model for the first time, and the runtime accepts a much larger request than before. The rules of the project ask for an independent review of both.

**Recommended:** Option A: This is what you decided for calls in a run (#513), and it fits while only you use `int` with made-up data.

| Option | Description |
| --- | --- |
| A | As for #513: an independent review agent reads the finished code before the judge is used in `int`. You arrange that and record it in #273, where the reviews by other people stay open |
| B | Another person reviews both before the pull request is merged |
| C | Another person reviews both after the merge, and the judge stays off everywhere until that is recorded in #273 |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-010](spec.md#functional-requirements), [FR-012](spec.md#functional-requirements), [FR-013](spec.md#functional-requirements).
Scope, premises and consequences: This judge in every environment. No environment has the speech model yet. Only one person uses int, with made-up data. Merging switches nothing on, because the judge is off until a deployment adds the speech model. The answer decides what has to happen before that.

## Blocked

Nothing.

## Settled

- Q1: A, with one addition: at most three calls wait at the same time, and one more gets Error at once
  with the same kind of reason. [marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/533#issuecomment-8172732000), for the version of P373-1.
  Covers: FR-007, FR-008, FR-009, SC-001, SC-003.
- Q2: A. The independent review isn't a condition for merging.
  [marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/533#issuecomment-8172732000), for the version of P373-1. Covers: FR-010, FR-012, FR-013.
