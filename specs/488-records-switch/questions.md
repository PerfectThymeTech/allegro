---
feature: 488-records-switch
gate: clarify
round: 1
status: answered
presentation_id: R488-1
---

# Open questions: clarify round 1

> Answered on 2026-12-28 in [this comment](https://github.com/PerfectThymeTech/allegro/pull/489#issuecomment-8155890972): Q1 with its own answer (an agent's review before `int`, another person's before other people or real callers), Q2 with A. The spec's [Clarifications](spec.md#clarifications) have both.

Two decisions need a person. Answer both in one pull request comment, for example
`@copilot R488-1 Q1: A, Q2: A`. `Q1: yes` accepts the recommendation. For another answer, write up to
five words. A question that you leave out stays open.

## Ready

## Q1: When the independent reviews are due

**Question:** When must another person have done the independent privacy and security reviews of conversation records?

Why it matters: The issue and the constitution disagree. The issue wants the reviews only before other people or real callers use records. [Constitution X](../../.specify/memory/constitution.md) wants postponed reviews done before something is first switched on, and here that is `int`. An issue can't make an exception to it, and the standing instruction on #176 doesn't cover switching on.

**Recommended:** Option A: It follows the constitution as it is and doesn't hold up this pull request. The cost: you can't try the two pages until another person has done both reviews.

| Option | Description |
| --- | --- |
| A | Before int is switched on. This pull request can merge without them, and the runbook names them as the first step |
| B | Before other people or real callers, as the issue says. The constitution is changed first, in its own pull request, and this one waits for it |

Depends on: none. Covers: [changed commitments](spec.md#changed-commitments), [#287](https://github.com/PerfectThymeTech/allegro/issues/287).

## Q2: Storage outside int

**Question:** May an environment other than `int` have the storage for records while recording is off?

Why it matters: The issue only refuses recording there. Storage alone records nothing, but it's protected against deletion and gives the runtime access that it doesn't need yet.

**Recommended:** Option A: The storage can't be taken back with a value, so nobody should create it by accident. Allowing it later is a small change to the check.

| Option | Description |
| --- | --- |
| A | No. The check refuses both values outside int |
| B | Yes. The check refuses only recording |

Depends on: none. Covers: [functional requirements](spec.md#functional-requirements).

## Blocked

None.

## Settled

None.

# Record for the agent

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "commit:504b97efb66699d0e4f2c27a2728dc7b0df3c3b9",
    "presentation_id": "R488-1",
    "ready_ids": [
      "Q1",
      "Q2"
    ],
    "prior_ids": []
  },
  "choices": [
    {
      "feature": "488-records-switch",
      "id": "Q1",
      "question": "When must another person have done the independent privacy and security reviews of conversation records?",
      "decision": "review-timing",
      "scope": "Switching records on in int with made-up data",
      "premises": [
        "The issue moves both reviews to #287, due before other people or real callers use records",
        "Constitution X requires postponed reviews before the first activation, and switching on int is the first activation",
        "The standing instruction on #176 doesn't cover activation"
      ],
      "consequences": "Decides what must happen between this merge and switching int on; the code is the same either way",
      "prerequisites": [],
      "options": {
        "A": "Before int is switched on. This pull request can merge without them, and the runbook names them as the first step",
        "B": "Before other people or real callers, as the issue says. The constitution is changed first, in its own pull request, and this one waits for it",
        "Short": "Another answer in up to five words"
      },
      "recommendation": "A",
      "rationale": "It follows the constitution as it is and doesn't hold up this pull request. The cost: you can't try the two pages until another person has done both reviews.",
      "requirements": [
        "spec.md#changed-commitments",
        "https://github.com/PerfectThymeTech/allegro/issues/287"
      ],
      "findings": [],
      "evidence": [],
      "presented": {
        "gate": "clarify",
        "revision": "commit:504b97efb66699d0e4f2c27a2728dc7b0df3c3b9",
        "presentation_id": "R488-1",
        "status": "ready"
      }
    },
    {
      "feature": "488-records-switch",
      "id": "Q2",
      "question": "May an environment other than `int` have the storage for records while recording is off?",
      "decision": "storage-outside-int",
      "scope": "Check of the environment files for every environment except int",
      "premises": [
        "The issue refuses recording outside int but doesn't mention the storage value",
        "The storage can't be removed with a value once it exists",
        "int is the only environment with a file today"
      ],
      "consequences": "Decides whether the check refuses one value or both outside int",
      "prerequisites": [],
      "options": {
        "A": "No. The check refuses both values outside int",
        "B": "Yes. The check refuses only recording"
      },
      "recommendation": "A",
      "rationale": "The storage can't be taken back with a value, so nobody should create it by accident. Allowing it later is a small change to the check.",
      "requirements": [
        "spec.md#functional-requirements"
      ],
      "findings": [],
      "evidence": [],
      "presented": {
        "gate": "clarify",
        "revision": "commit:504b97efb66699d0e4f2c27a2728dc7b0df3c3b9",
        "presentation_id": "R488-1",
        "status": "ready"
      }
    }
  ]
}
```
