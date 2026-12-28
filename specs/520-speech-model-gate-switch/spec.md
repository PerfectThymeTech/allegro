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

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Add a model for speech (Priority: P1)

The operator adds the model to the environment file and deploys, so that later features can use it.

**Why this priority**: Generated speech (#356) and the judge for speech and tone (#373) can't start without it.

**Independent Test**: Plan one environment with the value and one without, and read the runtime's status in both cases.

**Acceptance Scenarios**:

1. **Given** the environment file names the model, **When** the operator plans the deployment, **Then** it adds one deployment in the existing account, after the other two, and one runtime setting. It adds no account, network or role.
2. **Given** the file doesn't name it, **When** the operator plans, **Then** nothing changes.
3. **Given** the runtime has the setting, **When** the console asks for its status, **Then** the answer says that the model is there, and the console accepts it. Without the setting the answer is the same as today.
4. **Given** the model is deployed, **When** the operator takes the lines out again, **Then** the environment is as before.

### User Story 2 - Require a passed quality run (Priority: P1)

The operator requires a passed quality run, and from then on only a draft that passed can be published.

**Why this priority**: The gate is built but can't be used in any environment.

**Independent Test**: Plan an environment with the value, start the console with the resulting settings, and try to publish a draft with and without a passed run.

**Acceptance Scenarios**:

1. **Given** the value is `true`, **When** the operator plans, **Then** the console gets the setting that requires the result.
2. **Given** the value is `false` or missing, **When** the operator plans, **Then** the console gets no such setting.
3. **Given** the value is `true` without evaluation, **When** the files are checked or planned, **Then** both refuse it with a clear sentence.
4. **Given** the value is `true`, **When** the operator deploys without a new review, **Then** the console refuses to start, because the reviewed fingerprint has changed.
5. **Given** the value is taken out again and the earlier fingerprint restored, **When** the operator deploys, **Then** publishing works as before.

### Edge Cases

- The new model has the name of one of the other two deployments: the check of the files and the plan refuse it.
- The runtime gets an invalid name for the model: it refuses to start with the existing reason for an invalid setting.
- An older console gets the new status entry, for example during an update: it shows the runtime as unreachable until the console is updated. The documents say to update the console first.
- The plan would replace the new deployment: the delivery blocks it, as for the voice model.
- The gate is on, but callers have no judge that blocks a release: nothing can be published. The documents say so already.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: An environment MUST be able to add one model for speech with `app_environment.model.audio`, which has the same fields as `text` and `live`. Its deployment name MUST differ from the other two.
- **FR-002**: With the value, the plan MUST add exactly one deployment in the existing account, after the other two, and give the runtime `CALLER_AUDIO_DEPLOYMENT`. It MUST add no account, network or role.
- **FR-003**: With the setting, the runtime's status MUST say that the model is there, and the console MUST accept that status. Without it, the status and the runtime MUST be the same as today.
- **FR-004**: A plan that replaces the new deployment MUST stay blocked, as for `live`.
- **FR-005**: Taking the model's lines out again MUST return the environment to its earlier state. [NEEDS CLARIFICATION: the delivery blocks every plan that deletes a model deployment. May it allow this one? Q3]
- **FR-006**: With `app_environment.application.quality_gate_required = true` the console MUST get `CALLER_QUALITY_GATE=required`. With `false` or without the value it MUST get no such setting.
- **FR-007**: Both the check of the files and the plan MUST refuse the gate without `evaluation.enabled = true`, with a clear sentence. [NEEDS CLARIFICATION: the gate also needs drafts. Is it refused without them too? Q2]
- **FR-008**: Where the gate is on, only a draft that passed its quality run with its current content MUST be publishable. [NEEDS CLARIFICATION: the real console refuses to start with the gate today. Does this change let it start? Q1]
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
