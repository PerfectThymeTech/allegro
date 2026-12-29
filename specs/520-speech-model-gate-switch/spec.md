# Feature Specification: int · A model for speech, and the release gate as a switch

**Feature Branch**: `copilot/add-speech-model-release-gate`

**Issue**: #520

**Created**: 2026-12-28

**Status**: Draft

**Input**: [int · A model for speech, and the release gate as a switch](https://github.com/PerfectThymeTech/allegro/issues/520): add one optional value for a model that speaks and listens, and one that requires a passed quality run before a draft is published. Switch nothing on.

**Observed**: No environment has a model that speaks and listens, and the environment files know neither that model nor the release gate. The real console also refuses to start when the gate is set, even with drafts and evaluation on.

**Expected**: An operator adds a few lines to an environment's file and deploys, and the part is on. Without the lines, the environment stays as it is today.

```sdd-scope
{
  "repair": false,
  "expected": "An operator can add a speech model for the runtime and require a passed quality run before publishing, each with its own optional value in the environment file, and an environment without the values stays as it is",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Operators get two new values, and editors meet the existing refusals of the gate where it is on"},
    "intentChanged": {"value": "yes", "fact": "The real console refuses to start with the gate today; the issue expects it to work once deployed"},
    "interaction": {"value": "yes", "fact": "Where the gate is on, the existing messages about the quality result appear in the real console; none is new"},
    "interface": {"value": "yes", "fact": "Adds two optional environment values, one runtime setting and one optional entry in the runtime's status for the console"},
    "data": {"value": "no", "fact": "Stores nothing new and changes no stored item"},
    "access": {"value": "no", "fact": "The runtime's existing role on the model account covers the new deployment"},
    "security": {"value": "yes", "fact": "The gate controls what may go live, so it must never be shown as on without being enforced"},
    "privacy": {"value": "no", "fact": "Nothing calls the new model here, so no data is sent to it"},
    "breaking": {"value": "no", "fact": "Without the values nothing changes, and no environment sets them here"},
    "destructive": {"value": "no", "fact": "No data is deleted. Taking the model's lines out again removes only its deployment, which holds none and can be created again"},
    "irreversible": {"value": "no", "fact": "Both values can be removed, and the deployment can be created again"}
  }
}
```

Acceptance scenarios: new cases for each value present, absent and removed again, the refused combinations, and the status with and without the model, listed under the user stories below.

Visual decision: no new visuals. No page changes for the model, and the gate uses the existing messages.

Diagram decision: not required

## Clarifications

### Session 2026-12-28

- Q: Should this change also let the real console start with the release gate? (Q1, FR-008) → A: Yes. It starts with the gate when evaluation and drafts are on, and enforces it as the test host does. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/522#issuecomment-8167718406), P520-1)
- Q: Should the validation also refuse the gate when personal drafts are off? (Q2, FR-007) → A: Yes. It refuses the gate without evaluation or without drafts, and the sentence names what is missing. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/522#issuecomment-8167718406), P520-1)
- Q: May the protected delivery delete the new model deployment when its lines are taken out? (Q3, FR-005) → A: Yes, only this deletion. Replacing it stays blocked. ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/522#issuecomment-8167718406), P520-1)
- Q: Is the gate also refused with the older console, which has no drafts even where they are switched on? (Q4, FR-007) → A: Yes, by the same checks. Otherwise the console wouldn't start after the deployment. (agent decision Q4)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Add a model for speech (Priority: P1)

The operator adds the model to the environment file and deploys, so that later features can use it.

**Why this priority**: Generated speech (#356) and the judge for speech and tone (#373) can't start without it.

**Independent Test**: Plan one environment with the value and one without, and read the runtime's status in both cases.

**Acceptance Scenarios**:

1. **Given** the environment file names the model, **When** the operator plans the deployment, **Then** it adds one deployment in the existing account, after the other two, and one runtime setting. It adds no account, network or role.
2. **Given** the file doesn't name it, **When** the operator plans, **Then** nothing changes.
3. **Given** the runtime has the setting, **When** the console asks for its status, **Then** the answer says that the model is there, and the console accepts it. Without the setting the answer is the same as today.
4. **Given** the model is deployed, **When** the operator takes the lines out again, **Then** the delivery accepts the plan that deletes only this deployment, and the environment is as before.

### User Story 2 - Require a passed quality run (Priority: P1)

The operator requires a passed quality run, and from then on only a draft that passed can be published.

**Why this priority**: The gate is built but can't be used in any environment.

**Independent Test**: Plan an environment with the value, start the console with the resulting settings, and try to publish a draft with and without a passed run.

**Acceptance Scenarios**:

1. **Given** the value is `true`, **When** the operator plans, **Then** the console gets the setting that requires the result.
2. **Given** the value is `false` or missing, **When** the operator plans, **Then** the console gets no such setting.
3. **Given** the value is `true` without evaluation, without drafts or with the older console, **When** the files are checked or planned, **Then** both refuse it and name what is missing.
4. **Given** the gate, evaluation and drafts are on and reviewed, **When** the console starts, **Then** only a draft that passed with its current content can be published. Every other publish gets the refusal of today's test host.
5. **Given** the value is `true`, **When** the operator deploys without a new review, **Then** the console refuses to start, because the reviewed fingerprint has changed.
6. **Given** the value is taken out again and the earlier fingerprint restored, **When** the operator deploys, **Then** publishing works as before.

### Edge Cases

- The new model has the name of one of the other two deployments: the check of the files and the plan refuse it.
- The runtime gets an invalid name for the model: it refuses to start with the existing reason for an invalid setting.
- An older console gets the new status entry, for example during an update: it shows the runtime as unreachable until the console is updated. The documents say to update the console first.
- The plan would replace the new deployment: the delivery blocks it, as for the voice model.
- The gate is on, and someone publishes without a draft, for example with the command for the default prompts: the publish is refused and nothing is written. The documents say to make the change in a draft.
- The gate is on, but callers have no judge that blocks a release: nothing can be published. The documents say so already.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: An environment MUST be able to add one model for speech with `app_environment.model.audio`, which has the same fields as `text` and `live`. Its deployment name MUST differ from the other two.
- **FR-002**: With the value, the plan MUST add exactly one deployment in the existing account, after the other two, and give the runtime `CALLER_AUDIO_DEPLOYMENT`. It MUST add no account, network or role.
- **FR-003**: With the setting, the runtime's status MUST say that the model is there, and the console MUST accept that status. Without it, the status and the runtime MUST be the same as today.
- **FR-004**: A plan that replaces the new deployment MUST stay blocked, as for `live`.
- **FR-005**: Taking the model's lines out again MUST return the environment to its earlier state. The protected delivery MUST accept the deletion of this one deployment and MUST still block the deletion of the other two.
- **FR-006**: With `app_environment.application.quality_gate_required = true` the console MUST get `CALLER_QUALITY_GATE=required`. With `false` or without the value it MUST get no such setting.
- **FR-007**: Both the check of the files and the plan MUST refuse the gate without `evaluation.enabled = true`, without `data_store.drafts_enabled = true` or without the v2 console, and MUST name what is missing.
- **FR-008**: With the gate, evaluation and drafts on, the real console MUST start and let only a draft that passed its quality run with its current content be published, as the test host does. If one of them is missing, it MUST refuse to start with the existing reason.
- **FR-009**: Switching the gate on MUST change the reviewed fingerprint. Without the gate, the fingerprint MUST stay the same.
- **FR-010**: Without both values, the plan and the settings of both applications MUST be the same as today. This change MUST NOT select either value in any environment.
- **FR-011**: `validate_environment.py`, the check after a deployment and the contract test of the setting names MUST know both values.
- **FR-012**: The documents MUST describe both values, how to switch them on and off, the new fingerprint for the gate, and the model and version that `int` will use.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For an environment without the values, the plan shows no change and all existing checks pass.
- **SC-002**: With the model's value, the plan shows exactly one new deployment and one new runtime setting.
- **SC-003**: Every combination that can't work is refused before a deployment, with a sentence that names the missing value.
- **SC-004**: Each value can be switched on and off again by editing only the environment file and, for the gate, its fingerprint.

## Out of Scope

- Selecting either value in `int.tfvars.json`, and any deployment.
- Every call to the new model, including a check that it answers.
- Approval by a second person (#435). The console still refuses to start when an environment requires it.
- The separate Azure speech service.

## Assumptions

- The status only says that the model is set up, with its deployment name, and not whether it answers, because calls to it are out of scope. No page shows it yet.
- `int` will use `gpt-audio-1.5`, version `2026-02-23`, `GlobalStandard`. Microsoft lists it for Sweden Central, with retirement on 2027-08-24 ([regions](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability), [retirement](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule), read on 2026-12-28).
- Quota for the model belongs to the subscription and isn't created here, as for the other two.
- The reviews that the documents require before the gate is switched on (#273) stay due. This change doesn't settle them.
