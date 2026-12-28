---
feature: 520-speech-model-gate-switch
gate: clarify
round: 1
status: answered
presentation_id: P520-1
---

# Open questions: clarify round 1

Presentation ID: **P520-1**

Three points in the issue don't match what the code does today. Answer in one pull request comment, on any device.
To accept all recommendations: `@copilot P520-1 Q1: A, Q2: A, Q3: A`

You can also answer only some of them; the others stay open. After your answer I update the spec and check it again.
Your answer doesn't approve the implementation; I ask for that separately.

## Ready

## Q1: The gate in the real console

**Question:** Should this change also let the real console start with the release gate? (FR-008)

Why it matters: The issue calls the gate built, but only the test host enforces it. [The real console always refuses to start with it](https://github.com/PerfectThymeTech/allegro/blob/f782a5182b7e5e781fd00b495b7e991812e8dadf/code/management/management_app/settings.py#L248-L256), even with evaluation and drafts on. With only the Terraform value, an operator who sets it gets a console that doesn't start. The issue's scope doesn't name the console.

**Recommended:** Option A: Without it, the value can't do what the issue asks for: deploy, and the part is on.

| Option | Description |
| --- | --- |
| A | Yes. With evaluation and drafts on, the console starts and enforces the gate as the test host does. This is a small change to the console's start, with tests |
| B | No. Add only the Terraform value. The console keeps refusing to start with it until a separate issue changes that |
| Short | Your own answer (5 words or fewer) |

Depends on: nothing. Covers: FR-008 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/f782a5182b7e5e781fd00b495b7e991812e8dadf/specs/520-speech-model-gate-switch/spec.md#functional-requirements).

Scope: Start of the real console and its enforcement of the gate. Premises: The real console refuses to start with CALLER_QUALITY_GATE=required, also with drafts and evaluation on; The issue expects a part to be on after the deployment. Consequences: Decides whether the gate can be used in a deployed environment after this change.

## Q2: The gate without drafts

**Question:** Should the validation also refuse the gate when personal drafts are off? (FR-007)

Why it matters: The issue names only `evaluation.enabled` as a condition. The gate checks drafts, so [it can't work without them](https://github.com/PerfectThymeTech/allegro/blob/f782a5182b7e5e781fd00b495b7e991812e8dadf/docs/configuration-guide.md#quality-result-before-publishing), and the console then doesn't start. `int` has both on.

**Recommended:** Option A: The mistake shows up before a deployment instead of as a console that doesn't start.

| Option | Description |
| --- | --- |
| A | Yes. The check of the files and the plan refuse it without `evaluation.enabled` or `data_store.drafts_enabled`, and the sentence names what is missing |
| B | No. They refuse it only without evaluation. Without drafts, the console refuses at its start, after the deployment |
| Short | Your own answer (5 words or fewer) |

Depends on: nothing. Covers: FR-007 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/f782a5182b7e5e781fd00b495b7e991812e8dadf/specs/520-speech-model-gate-switch/spec.md#functional-requirements).

Scope: Conditions of the gate in the validation of the environment files and the plan. Premises: The gate applies only to drafts; The issue names only evaluation as a condition. Consequences: Decides when an operator learns that the gate can't work without drafts.

## Q3: Taking the model out again

**Question:** May the protected delivery delete the new model deployment when its lines are taken out? (FR-005)

Why it matters: Your second scenario says that the environment is then as before. But [the delivery blocks every plan that deletes a model deployment](https://github.com/PerfectThymeTech/allegro/blob/f782a5182b7e5e781fd00b495b7e991812e8dadf/code/tools/scripts/terraform_delivery.py#L328-L360), so taking the lines out would stop the next deployment. Your constraint names only replacing, which stays blocked either way.

**Recommended:** Option A: Your second scenario needs it, and the deployment holds no data and can be created again.

| Option | Description |
| --- | --- |
| A | Yes. Allow only this deletion, as for the console's grants when evaluation is switched off. The plan still shows it and needs the usual approval |
| B | No. The deletion stays blocked, and the documents say that the lines can't simply be taken out again |
| Short | Your own answer (5 words or fewer) |

Depends on: nothing. Covers: FR-005 in the [spec](https://github.com/PerfectThymeTech/allegro/blob/f782a5182b7e5e781fd00b495b7e991812e8dadf/specs/520-speech-model-gate-switch/spec.md#functional-requirements).

Scope: Deletion of the speech model's deployment by the protected delivery. Premises: The delivery blocks every plan that deletes a model deployment; The issue expects the environment to be as before once the lines are out; Replacing the new deployment stays blocked. Consequences: Decides whether the model can be switched off through the normal deployment.

## Blocked

None.

## Settled

All three were answered with A by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/522#issuecomment-8167718406) and are recorded in the [spec](spec.md#clarifications).

<!-- Frozen record of this presentation; don't edit. -->

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "commit:f782a5182b7e5e781fd00b495b7e991812e8dadf",
    "presentation_id": "P520-1",
    "ready_ids": [
      "Q1",
      "Q2",
      "Q3"
    ],
    "prior_ids": []
  },
  "status": {
    "Q1": "ready",
    "Q2": "ready",
    "Q3": "ready"
  },
  "options": {
    "Q1": {
      "A": "Yes. With evaluation and drafts on, the console starts and enforces the gate as the test host does. This is a small change to the console's start, with tests",
      "B": "No. Add only the Terraform value. The console keeps refusing to start with it until a separate issue changes that"
    },
    "Q2": {
      "A": "Yes. The check of the files and the plan refuse it without `evaluation.enabled` or `data_store.drafts_enabled`, and the sentence names what is missing",
      "B": "No. They refuse it only without evaluation. Without drafts, the console refuses at its start, after the deployment"
    },
    "Q3": {
      "A": "Yes. Allow only this deletion, as for the console's grants when evaluation is switched off. The plan still shows it and needs the usual approval",
      "B": "No. The deletion stays blocked, and the documents say that the lines can't simply be taken out again"
    }
  }
}
```
