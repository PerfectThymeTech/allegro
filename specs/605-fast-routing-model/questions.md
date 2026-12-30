---
feature: 605-fast-routing-model
gate: clarify
round: 1
status: answered
presentation_id: P605C1
---

# Open questions: clarify round 1

Answered by @marvinbuss on 2026-12-30 with option A for Q1, Q2 and Q3 in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8229318517).

Presentation ID: **P605C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all three recommendations:

`@copilot P605C1 Q1: yes, Q2: yes, Q3: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

One decision about the look is already made, and you can overturn it in the same
comment: the choice is a field "Model" below the name and community of an agent,
in today's page and in the new Studio, with one sentence that says which one is
suggested.

## Ready

## Q1: Agents without a choice

**Question:** Which model does an agent use as long as nobody has chosen one? (FR-008)

Why it matters: No published version has a choice yet. So this decides whether adding the model alone already changes calls. The issue says that the second model is used only when somebody chooses it, and also that Routing and Welcome suggest "Fast".

**Recommended:** Option A: Thorough, until an editor chooses "Fast". Adding the model then changes no call, and you can compare both in the Test Lab before you publish. The price is one more step: choose "Fast" for two agents and publish.

| Option | Description |
| --- | --- |
| A | Thorough. Agent Studio marks "Fast" as suggested for Routing and Welcome, and it applies once an editor chooses it and publishes. |
| B | Routing and Welcome use Fast as soon as the environment has a second model. All others use Thorough. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-008 in the [spec](spec.md).
Scope, premises and consequences: Environments with a second text model. The issue says that the second model is used only when somebody chooses it. No published version has a choice yet. Decides whether adding the model alone changes calls.

## Q2: A failed request to the fast model

**Question:** What happens when a request to the fast model fails or takes too long? (FR-012)

Why it matters: Today, a failed request isn't repeated. With two models, the strong one could step in, but the caller then waits for both attempts.

**Recommended:** Option A: No second attempt, as today. Failures behave the same for both models, and no caller waits for two attempts. If the log shows that the fast model often fails, option B can follow in its own issue.

| Option | Description |
| --- | --- |
| A | The same as today when the present model fails. The log says that it was the fast model. |
| B | The runtime asks the strong model once. The caller may still get an answer, but later, and some requests are paid for twice. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-012 in the [spec](spec.md).
Scope, premises and consequences: Requests of agents that are set to Fast. Today, the runtime does not repeat a failed request to the text model. Decides between the behavior of today and one more attempt.

## Q3: Taking the fast model out

**Question:** May the protected delivery delete the fast model once the environment file no longer names it? (FR-005)

Why it matters: The delivery refuses to delete anything that isn't on its list. The speech model is on it and goes in one deployment. A voice model must first be out of use, so it takes two.

**Recommended:** Option A: Yes, in one deployment, like the speech model. It is the simplest way, and nothing is lost for good. A conversation that runs at that moment can lose an answer. The guide will therefore say to choose "Thorough" and publish first.

| Option | Description |
| --- | --- |
| A | Yes, in one deployment, like the speech model. Agents set to "Fast" then use the strong model. |
| B | Yes, but in two deployments, like a voice model: the first stops its use, the second deletes it. |
| C | No. The delivery refuses, and a person deletes it. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-005 in the [spec](spec.md).
Scope, premises and consequences: The protected delivery to an environment. The speech model may be deleted in one deployment (#520). A voice model may be deleted only when it is not in use (#586). Decides how many deployments it takes to remove the fast model.

## Blocked

None.

## Settled

- Q1: A, by @marvinbuss in [the reply](https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8229318517), on the list of `27df803`. Covers: FR-008.
- Q2: A, by @marvinbuss in [the reply](https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8229318517), on the list of `27df803`. Covers: FR-012.
- Q3: A, by @marvinbuss in [the reply](https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8229318517), on the list of `27df803`. Covers: FR-005.

## Superseded

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:27df803a76278c3a7e3c946f34c2618d5373e024",
  "presentation_id": "P605C1",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "605-fast-routing-model",
   "id": "Q1",
   "question": "Which model does an agent use as long as nobody has chosen one?",
   "decision": "default-model",
   "scope": "Environments with a second text model.",
   "premises": [
    "The issue says that the second model is used only when somebody chooses it.",
    "No published version has a choice yet."
   ],
   "consequences": "Decides whether adding the model alone changes calls.",
   "prerequisites": [],
   "options": {
    "A": "Thorough. Agent Studio marks \"Fast\" as suggested for Routing and Welcome, and it applies once an editor chooses it and publishes.",
    "B": "Routing and Welcome use Fast as soon as the environment has a second model. All others use Thorough.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Thorough, until an editor chooses \"Fast\". Adding the model then changes no call, and you can compare both in the Test Lab before you publish. The price is one more step: choose \"Fast\" for two agents and publish.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:27df803a76278c3a7e3c946f34c2618d5373e024",
    "presentation_id": "P605C1",
    "status": "ready"
   }
  },
  {
   "feature": "605-fast-routing-model",
   "id": "Q2",
   "question": "What happens when a request to the fast model fails or takes too long?",
   "decision": "fast-failure",
   "scope": "Requests of agents that are set to Fast.",
   "premises": [
    "Today, the runtime does not repeat a failed request to the text model."
   ],
   "consequences": "Decides between the behavior of today and one more attempt.",
   "prerequisites": [],
   "options": {
    "A": "The same as today when the present model fails. The log says that it was the fast model.",
    "B": "The runtime asks the strong model once. The caller may still get an answer, but later, and some requests are paid for twice.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "No second attempt, as today. Failures behave the same for both models, and no caller waits for two attempts. If the log shows that the fast model often fails, option B can follow in its own issue.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:27df803a76278c3a7e3c946f34c2618d5373e024",
    "presentation_id": "P605C1",
    "status": "ready"
   }
  },
  {
   "feature": "605-fast-routing-model",
   "id": "Q3",
   "question": "May the protected delivery delete the fast model once the environment file no longer names it?",
   "decision": "fast-deletion",
   "scope": "The protected delivery to an environment.",
   "premises": [
    "The speech model may be deleted in one deployment (#520).",
    "A voice model may be deleted only when it is not in use (#586)."
   ],
   "consequences": "Decides how many deployments it takes to remove the fast model.",
   "prerequisites": [],
   "options": {
    "A": "Yes, in one deployment, like the speech model. Agents set to \"Fast\" then use the strong model.",
    "B": "Yes, but in two deployments, like a voice model: the first stops its use, the second deletes it.",
    "C": "No. The delivery refuses, and a person deletes it.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "Yes, in one deployment, like the speech model. It is the simplest way, and nothing is lost for good. A conversation that runs at that moment can lose an answer. The guide will therefore say to choose \"Thorough\" and publish first.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:27df803a76278c3a7e3c946f34c2618d5373e024",
    "presentation_id": "P605C1",
    "status": "ready"
   }
  }
 ]
}
```
