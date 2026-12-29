# Implementation Plan: int · A model for speech, and the release gate as a switch

**Branch**: `copilot/add-speech-model-release-gate` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

Two optional values in the environment file, each off when it is missing:

- `app_environment.model.audio` adds a third deployment beside `text` and `live`, gives the runtime its name, and
  the runtime's status passes the name on to the console. Nothing calls the model.
- `app_environment.application.quality_gate_required` gives the console the setting of #465. The real console
  then starts with the gate and enforces it, which only the test host can do today.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, security", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because the gate decides what may go live and the protected delivery accepts one more deletion. The change itself is small: it follows `live` in `modules/model-access` and `drafts_enabled` in the variables, and connects parts of #465 and #481 that already exist.

Checks: `ci.py check`, `terraform test` with the mocked plans of `modules/model-access` and `app_environment`, and the pytest files named in [quickstart.md](quickstart.md). CI runs them in the jobs that `Project checks` aggregates.

Impact: on merge nothing changes for anyone, because no environment has a value. Later, the model costs only what is used, and nothing uses it yet. The gate stops every publish without a passed run, for editors and for the default prompts command.

Rollout: this change selects nothing. A separate change edits `int.tfvars.json`. For the model: finish its platform review in #273, update the console, then add the lines and deploy. For the gate: finish its reviews in #273, set the value with the new reviewed fingerprint, and deploy.

Success and failure checks: tests prove that without the values the plan, both applications' settings, the status and the fingerprint are those of today; that each value adds exactly what the spec names; that each refused combination names the missing value; and that the real console refuses to publish a draft that hasn't passed. After a deployment, `check_environment.py` compares the settings and the model deployments with the environment file.

Recovery: take the lines out and deploy. For the model, the delivery accepts the deletion of its deployment, which holds no data. For the gate, also restore the earlier reviewed fingerprint; drafts and results stay, and publishing works as before. Reverting the commits removes both values.

## Technical Context

**Language/Version**: Python as locked in each application, Terraform 1.17.2

**Primary Dependencies**: the existing FastAPI, Reflex, azurerm and azapi versions. No new one.

**Storage**: none new

**Testing**: pytest, `terraform test` with mocked providers; Ruff, mypy, `terraform fmt` and TFLint through `ci.py check` and the `terraform` job

**Target Platform**: Azure Container Apps and the existing Foundry account

**Project Type**: two web applications with Terraform

**Performance Goals**: unchanged. The status makes no additional call.

**Constraints**: no new account, network, role, key or service; no change of `int.tfvars.json`

**Scale/Scope**: two tasks, one for each user story

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing account, applications and environment file. Terraform manages the deployment.
- **II**: no key and no new permission. The server enforces the gate, and refuses to start if it can't.
- **III**: the documents change in the same commits.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: a person answered Q1 to Q3. The other decisions are logged agent decisions. Implementation waits for approval.
- **XIII**: only this feature's directory and `code/` and `docs/` change, no shared asset.
- **XVI**: no general switch mechanism and no list of models. Two values, as asked.
- **XVII**: no page changes.
- **XVIII**: no model or agent behavior changes, because nothing calls the new model.

## Design

The exact names, values and refusals are in [the contract](contracts/environment-values.md).

### The speech model (US1)

- **Terraform**: `modules/model-access` gets an optional `audio` with the fields and rules of `text`. Its
  deployment is created after `live`, because the account accepts one change at a time, and its version never
  upgrades by itself. The root passes the value on and gives the runtime `CALLER_AUDIO_DEPLOYMENT` only when it is
  there.
- **Delivery**: `terraform_delivery.py` accepts the deletion of exactly this deployment, in the way it accepts the
  grants that the evaluation switch removes. Replacing it stays blocked, and so does deleting `text` or `live`.
- **Runtime**: one optional setting, checked like the text deployment's name. The status gets the entry `audio`
  only when the setting is there. It is no check that the model answers.
- **Console**: the client for the status accepts the entry and still refuses every other unknown field.
- **Checks**: `validate_environment.py` checks the group like `text`. `check_environment.py` expects the setting
  and the named deployment when the file has the value, and no setting when it hasn't.

### The release gate (US2)

- **Terraform**: `true` gives the console `CALLER_QUALITY_GATE=required`. Three validations refuse it: without evaluation,
  without drafts and without the v2 console. Each has its own sentence, so the plan names exactly what is missing.
  `validate_environment.py` does the same.
- **Start**: the console's own check refuses the gate only when evaluation or drafts are missing, with the reasons
  of today. The older console counts as "without drafts". Local mode refuses the gate as today.
- **Enforcement**: `composition.py` passes the requirement to the draft writer and to the gate, as the test host
  does. As there, the console refuses to start when writer and gate disagree, for example because the results can't
  be read at all. Direct publishing is already refused where the gate is required.
- **Fingerprint**: no change of code. It already includes the setting when it is there, and leaves it out otherwise.

Flow: The operator adds a value → the check of the files and the plan accept or refuse it → deploy → the check after the deployment compares both. With the gate on, an editor tests a draft on Quality and publishes it on Releases, or reads there why it can't be published.

Layout: No change. The release card shows the row and the reasons it already has.

Reading order: No change. No element is added.

Accessible use: No new control or text. The existing reasons at the publish button are words, not only colors.

## Rejected alternatives

| Alternative | Why not |
| --- | --- |
| A map of any number of models | The issue asks for one with fixed use. The runtime needs a name for each purpose |
| The separate Azure speech service | It needs a key in a private network, and the account allows none |
| Check in the status that the speech model answers | It would call the model, which is out of scope |
| Remove the deployment by hand before the lines | A manual step outside Terraform. Q3 was answered with A |
| Let the console alone refuse a wrong combination | The mistake would show up only after the deployment. Q2 was answered with A |

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| The gate looks on but isn't enforced | The setting reaches the writer and the gate. A mismatch stops the start, and a test publishes against the real composition |
| The delivery accepts too much | One exact address, deletion only. Tests cover its replacement and the deletion of the other two |
| An older console can't read the new status | The entry exists only with the value. The runbook says to update the console first |
| Quota for the model is missing | The deployment fails with Azure's reason, and the other two keep working |
| The model retires on 2027-08-24 | The runbook names the date |

**Disabled increment** (constitution, Principle X). No environment gets a value here, and the tests of *Success and
failure checks* prove that nothing changes without them. Taking the lines out undoes each. Two independent reviews are
therefore asked to wait for [#273](https://github.com/PerfectThymeTech/allegro/issues/273), owner @marvinbuss, who names other people:

- **Security**: how the real console enforces the gate. Due before the gate is selected in any environment.
- **Platform**: the deletion that the delivery accepts, and the cost of the deployment. Due before the model is
  selected in any environment.

The approval of this plan decides that. The reviews of the pull request aren't deferred.

## Project Structure

```text
code/infra/terraform/modules/model-access/   the optional deployment
code/infra/terraform/app_environment/        both values, their rules and settings
code/backend/src/caller_runtime/             the setting and the status entry
code/management/management_app/              start and enforcement of the gate, status client
code/tools/scripts/                          delivery, check of the files, check after a deployment
docs/                                        configuration guide, platform and delivery runbooks, status
```

**Structure Decision**: existing files only. No new module, service or page.
