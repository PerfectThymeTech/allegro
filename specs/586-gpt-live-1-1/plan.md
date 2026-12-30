# Implementation Plan: Use GPT-Live 1.1 and switch between voice models

**Branch**: `copilot/feature-use-gpt-live-1-1` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Summary

- **A second voice deployment.** An environment file can have `model.live_alternate` beside `model.live`, and
  `model.live_in_use` names the one that speaks. Switching changes two settings of the runtime and no deployment.
- **The runtime reads the deployment and its model** from its settings. Without them it uses `gpt-live-1` as today.
- **The right words.** One small module knows the words for each model. The runtime uses it for the texts that it
  owns, never for a text of an author.

Evidence: {"track": "high-risk", "reason": "intentChanged, interface, security", "required": ["spec", "ledger", "scope", "expected outcome", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because the protected delivery accepts one more kind of deletion and an approved rule, that only `gpt-live-1` speaks, is replaced. The change follows the speech model of #520 in Terraform, the checks and the settings, so it adds no new mechanism.

Checks: `ci.py check` (Ruff, mypy, locks), `verify_terraform.py check` with the mocked plans of `modules/model-access` and `app_environment`, and the pytest files named in [quickstart.md](quickstart.md). CI runs them in the jobs that `Project checks` aggregates.

Impact: on merge nothing changes for callers, because no environment gets a value. The next plan of `int` adds, changes and deletes nothing. It only notes that the voice deployment moved from `azurerm_cognitive_deployment.live` to `live[0]` in the state. Later, a second deployment costs only what is used, but its capacity counts against the quota of the subscription.

Rollout: this change selects nothing. A later change edits `int.tfvars.json` in two steps: add the second deployment, then name it in `live_in_use`. The platform review under *Risks and deferred reviews* comes before the first step, and a manual check in the Test Lab (Principle XVIII) right after the second one, before anybody else uses it.

Success and failure checks: tests prove that without the values the plan, the settings, the start of a session and its instructions are those of today; that with `gpt-live-1.1` the start has the new deployment and no `<|SpawnThinking|>` in the runtime's texts; that each refused combination names its value; and that the delivery blocks the deletion of a voice deployment in use. After a deployment, `check_environment.py` compares the settings and deployments with the file. A switch has failed if voice calls don't start or requests aren't handed to the agents.

Recovery: name the earlier deployment in `live_in_use` again and deploy. Only two settings of the runtime change, and nothing stored needs a repair. This works as long as the earlier deployment hasn't been taken out. Reverting the commits works after the new values are out of the files; the move in the state then needs the reverse `moved` block, which the runbook shows.

## Technical Context

**Language/Version**: Python as locked in each application, Terraform 1.17.2

**Primary Dependencies**: the existing FastAPI, OpenAI SDK and azurerm versions. No new one.

**Storage**: none new, and no stored item changes

**Testing**: pytest, `terraform test` with mocked providers; Ruff, mypy, `terraform fmt` and TFLint through `ci.py check` and the `terraform` job

**Target Platform**: Azure Container Apps and the existing Foundry account

**Project Type**: a web service with Terraform. The console doesn't change.

**Performance Goals**: unchanged. No additional call; a few text replacements at the start of a session.

**Constraints**: no change of `int.tfvars.json`, of a stored text or of the console; no new account, network, role or key

**Scale/Scope**: five tasks

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing account, runtime and environment file. Terraform manages both deployments.
- **II**: no key and no new permission. The delivery stays closed when it can't tell what is in use.
- **III**: each task changes its documents in the same commit, including the diagram in `docs/environments.md`.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: a person answered Q1 to Q3. Implementation waits for a person's approval.
- **XIII**: only this feature's directory, `code/` and `docs/` change, no shared asset.
- **XVI**: two fixed places and one table of words, no list of any number of models.
- **XVII**: no page changes.
- **XVIII**: a later model changes how the voice behaves. The runbook requires the recorded check in the Test Lab before
  release. Here nothing is released.

## Design

Names, values and refusals are in [the contract](contracts/voice-model.md), fields and rules in
[data-model.md](data-model.md).

### The words for each model (US2)

- **One place**: `domain/voice_commands.py` has the table of words and one function, `for_model(text, model)`. For
  `gpt-live-1` it returns the text unchanged. For the later models it replaces both phrases, `Generate …` and
  `Do not generate …`. A new phrase, or a model with other words, is one line there.
- **Three uses**, each only for text that the runtime owns:
  1. the voice text of a workflow, if it is a shipped one,
  2. the fixed sentences of the delegation scope, at the start and in updates, before the descriptions of the
     communities are added,
  3. the fixed instructions of the simulated caller, before the caller's language and mood are added.
- **Shipped texts**: `modality_defaults.py` lists the SHA-256 of every voice text that a release had: three so far. A
  text that is identical to one of them counts as shipped.
- **#583 and #581**: whoever merges second needs little. After #583, a test fails until the new text's hash is added;
  the old one stays. #581 needs nothing: its sentence is in the fixed instructions, and its phrase is in the table.
  A test checks that no text of the runtime keeps `<|SpawnThinking|>` with a later model, so a new phrase can't be
  forgotten.

### The deployment in the runtime (US1)

- **Settings**: `CALLER_LIVE_DEPLOYMENT` and `CALLER_LIVE_MODEL`, both or neither. The runtime never guesses the model
  from a name.
- **Adapter**: it requests the deployment by its name. In the answer of Foundry it accepts that name or the name of the
  model, because it isn't documented which of them Foundry returns when they differ. Everything else in the answer is
  compared as today.
- **Same for all sessions**: calls and simulated callers already use the same adapter. The status page shows the
  deployment in its existing field `model`, so an older console keeps working.
- **The pinned version** `2026-09-10` in the runtime's options applies only to `gpt-live-1`. The version of each
  deployment is in the environment file.

### Terraform and checks (US1)

- **Two equal places**: `live` and `live_alternate` have the same fields and rules. Either can be taken out when it
  isn't in use, so the next model can take its place. That is why `live` gets a `count`, and a `moved` block keeps
  the existing deployment. Both get the raw type that `audio` has, with the same validation. The typed object of
  today would drop an unknown field without a word.
- **Order**: text, `live`, `live_alternate`, speech model, because the account accepts one change at a time.
- **Settings only when needed**: the runtime gets the two settings only if the deployment in use isn't exactly
  `gpt-live-1` with the model `gpt-live-1`. So today's settings stay the same.
- **Checks**: `validate_environment.py` applies the same rules before a plan. `check_environment.py` compares the
  settings and the names of the deployments afterwards.

### The delivery (US1)

`terraform_delivery.py` reads from the plan which voice deployment the runtime uses before and after the change: the
setting `CALLER_LIVE_DEPLOYMENT`, or `gpt-live-1` without it. It accepts the deletion of a voice deployment only if its
name is neither. If the runtime isn't in the plan or the setting can't be read, the deletion is blocked. Every
replacement stays blocked.

### The scripts (US1)

The probes and the script for the voice samples read the same two settings with the same default. The probes also get
the words for the model. `verify_multimodal.py` stays: it checks a reviewed record of `gpt-live-1` and opens no voice
session.

## Rejected alternatives

| Alternative | Why not |
| --- | --- |
| Replace the words in everything that is sent | It would also change an author's own text, which the issue forbids |
| Guess the words from the name of the deployment | A name such as `voice-next` says nothing. A wrong guess stops the handing over |
| Store the text with a placeholder | It changes stored texts and what editors see, and older versions would still need the replacement |
| Compare only with the current shipped text | Q3 was answered with A |
| A map of any number of voice deployments | Two places are enough to switch, and a map changes every address as well |
| Keep `live` fixed and make only the second place removable | After the switch, `gpt-live-1` could never be taken out, so there's no place for `gpt-live-1.2` |
| Change the model inside the existing deployment | That is a gap, and no quick way back |
| Let the delivery delete either place without a check | Q2 allows only one that is in use neither before nor after |

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| Foundry's answer for `gpt-live-1.1` has a field that the runtime doesn't know | The call fails with the existing reason, and the first check finds it. Switch back. Tests can't show this |
| A voice of the catalog is missing in Foundry for a later model | Not expected: the table of voices isn't limited to one model. The first check uses the voices of the workflows. Switch back |
| The voice stops handing over requests | The Test Lab check covers it before release. Switch back |
| The new words read oddly in one shipped sentence: "Only Delegate to the backend does." | Accepted: the words are those of the issue. #583 can reword the sentence |
| A small edit makes a shipped text an own one, so it keeps the old command | Wanted: an author's text is never changed. The guide says which words to change |
| The delivery accepts too much | Two exact addresses, deletion only, and only with proof of what is in use. Tests cover each refusal |
| #583 or #581 merges first | One hash or nothing to add, and tests that fail until it's done |

**Disabled increment** (constitution, Principle X). No environment gets a value here, and the tests of *Success and
failure checks* prove that nothing changes without them. Taking the values out undoes it. One independent review is
therefore asked to wait for [#273](https://github.com/PerfectThymeTech/allegro/issues/273), as for the speech model of
#520, with @marvinbuss as owner:

- **Platform**: the second voice deployment, its cost and quota, and the deletion that the delivery accepts. Due before
  a second voice deployment is added to any environment.

The approval of this plan decides that. The reviews of the pull request aren't deferred.

## Project Structure

```text
code/backend/src/caller_runtime/             words, settings, adapter, status
code/infra/terraform/modules/model-access/   the two places for a voice deployment
code/infra/terraform/app_environment/        values, their rules and the settings
code/tools/scripts/                          checks, delivery, probes and voice samples
docs/                                        runbooks, configuration guide, status, architecture
```
