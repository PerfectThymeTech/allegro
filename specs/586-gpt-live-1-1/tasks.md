# Tasks: Use GPT-Live 1.1 and switch between voice models

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the contract](contracts/voice-model.md)

Each task is one pushed commit with its tests first, and leaves every environment as it is. No task changes a file
below `code/infra/environments`. Results go into the ledger history (`gates.py log`), never into this file. There is
no setup and nothing shared to build first.

## Phase 1: User Story 2 — The right words for each model (P1)

**Goal**: The runtime's own texts fit the model, and an author's text stays as it is. **Independent test**: start sessions for each model with the shipped and an own text, and compare what is sent.

- [X] T001 [US2] Fit the runtime's voice texts to the model in one place, `code/backend/src/caller_runtime/domain/voice_commands.py`, following *Voice texts* in [data-model.md](data-model.md#voice-texts) (FR-009 to FR-012)
  - Runtime: the table of words and `for_model` in the new module; the option `live_model` with the default `gpt-live-1` in `code/backend/src/caller_runtime/composition.py`, handed to the three uses: `live_instructions` there, the fixed sentences in `services/delegation_update.py` (at the start, and in updates through `services/conversation.py`), and the fixed part of `voice_instructions` in `domain/caller_voice.py`.
  - Shipped texts: the three hashes of [research.md](research.md#which-texts-are-shipped) beside the text in `services/modality_defaults.py`.
  - Documents: in `docs/configuration-guide.md`, which words an own voice text needs for each model, and that only an unchanged shipped text is adapted; in `docs/architecture.md`, where the words are chosen.
  - Tests first, as one table in the new `code/backend/tests/unit/test_voice_commands.py`: both phrases for the three models, and a text without them. In `test_delegation_update.py` and `test_caller_voice.py` beside it: the fixed sentences change, a description and a mood with the command don't.
  - Tests first in `code/backend/tests/contract/test_modality_defaults.py`: the hash of the current text is in the list, and no text of the runtime keeps `<|SpawnThinking|>` with a later model.
  - Tests first in `code/backend/tests/integration/test_live_composition.py` and `test_voice_delegation_context.py`: with `gpt-live-1`, the instructions are identical to those of today; with `gpt-live-1.1`, the shipped text, a text with a hash from the list and an update have the new words; an own text and a shipped one with one changed character are sent unchanged. In `code/management/tests/unit/test_default_prompts.py`: a published default text is identical to the shipped one.
  - Check: the pytest files above pass, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` (`docs/testing.md`) passes.

## Phase 2: User Story 1 — Switch the voice model and back (P1)

**Goal**: The operator adds a second voice model, switches with one value, and takes the unused one out. **Independent test**: plan with today's values, with a second model and with the choice, and start a session with the resulting settings.

- [ ] T002 [US1] Take the voice deployment and its model from the settings `CALLER_LIVE_DEPLOYMENT` and `CALLER_LIVE_MODEL` of [data-model.md](data-model.md#settings-of-the-runtime), with the refusals of *Runtime* in [the contract](contracts/voice-model.md#runtime) (FR-003, FR-004, FR-019)
  - Runtime, below `code/backend/src/caller_runtime/`: the settings in `settings.py`, handed over in `live.py` and `composition.py`; the request and the check of the answer in `adapters/gpt_live.py`; the deployment in use in `api/status.py`. The pinned version stays for `gpt-live-1` only. The adapter's `binding_hash` names the deployment instead of the fixed name, so it stays identical for `gpt-live-1`. The description of `domain/voices.py` says that its source isn't limited to one model ([research.md](research.md#the-voices)).
  - Documents: `voice.model` in `docs/conversation-endpoints.md`; the fixed name in `docs/architecture.md`, `docs/configuration-guide.md` and the review table of `docs/development-setup.md`.
  - Tests first in `code/backend/tests/unit/test_live_settings.py`: both settings, neither, and one table of the refused ones.
  - Tests first in `code/backend/tests/contract/test_gpt_live.py`: the start for `gpt-live-1` is identical to today's; for `gpt-live-1.1`, also with another deployment name, it has the deployment and the matching instructions; the answer is accepted with either name and refused with a third.
  - Tests first: the status in `code/backend/tests/contract/test_status_endpoint.py`, and a call and a simulated caller with the same deployment in `code/backend/tests/integration/test_live_composition.py`.
  - Tests first in `code/tools/tests/test_application_settings_contract.py`: the runtime knows the two settings, and Terraform doesn't yet, as for `CALLER_DRAFT_APPROVAL` of the console.
  - Check: these files pass, and `ci.py check` as in T001 passes.
- [ ] T003 [US1] Add the second voice deployment and the choice to the environment file, with the fields of [data-model.md](data-model.md): `app_environment.model.live.deployment`, `app_environment.model.live.model`, `app_environment.model.live.version`, `app_environment.model.live.sku`, `app_environment.model.live.capacity`; `app_environment.model.live_alternate.deployment`, `app_environment.model.live_alternate.model`, `app_environment.model.live_alternate.version`, `app_environment.model.live_alternate.sku`, `app_environment.model.live_alternate.capacity`; and `app_environment.model.live_in_use`. Follow *Refusals before a deployment* of [the contract](contracts/voice-model.md#refusals-before-a-deployment) (FR-001, FR-002, FR-005 to FR-007)
  - Terraform: both optional deployments, their order, the `moved` block and the output of the one in use in `code/infra/terraform/modules/model-access/` (`main.tf`, `variables.tf`, `outputs.tf`, `README.md`); the values, their rules and the two settings in `code/infra/terraform/app_environment/` (`variables.tf`, `model_access.tf`, `container_apps.tf`).
  - Checks: the same rules in `code/tools/scripts/validate_environment.py`; the settings and the names of the deployments in `code/tools/scripts/check_environment.py`.
  - Documents: a section *Voice model* in `docs/runbooks/platform.md` with the values, adding, switching, the check in the Test Lab before a release, switching back, the platform review of #273 before the first step, and the reverse `moved` block; the names in `docs/runbooks/environment-bring-up.md`; the diagram in `docs/environments.md`.
  - Tests first in `code/infra/terraform/modules/model-access/tests/model_access.tftest.hcl` and `code/infra/terraform/app_environment/tests/composition.tftest.hcl`: today's values give one voice deployment and no new setting; a second one adds one deployment; the choice changes only the two settings, also back; only `live_alternate` works with the choice; each refusal. The existing tests, also in `synthetic_evaluation.tftest.hcl` there, use the new address.
  - Tests first in `code/tools/tests/`: the same refusals in `test_validate_environment.py`, each naming its value, and a voice deployment with another name than its model is now valid; settings and deployments that match and that don't in `test_check_environment.py`; in `test_application_settings_contract.py`, Terraform now knows the two settings too.
  - Check: `uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check` (`docs/development-setup.md`), these pytest files and `ci.py check` pass, and `git diff origin/main -- code/infra/environments` is empty.
- [ ] T004 [US1] Accept the deletion of a voice deployment that isn't in use in `code/tools/scripts/terraform_delivery.py`, following *Protected delivery* in [the contract](contracts/voice-model.md#protected-delivery) (FR-008)
  - Delivery: the two exact addresses, and the setting of the runtime before and after, read from the plan. Everything that can't be read blocks.
  - Documents: the exception in `docs/runbooks/terraform-delivery.md`, and taking a voice model out, in a deployment of its own, in `docs/runbooks/platform.md`.
  - Tests first in `code/tools/tests/test_terraform_delivery.py`, as one table for both addresses: unused before and after; in use before, after, or both; without the setting; a missing runtime, an unknown or malformed setting; replaced in both orders. A new address in the state counts as no change.
  - Check: this file and `ci.py check` pass.
- [ ] T005 [US1] Let the scripts that open a voice session use the deployment of the settings: `code/tools/scripts/probes/common.py`, `probes/live_instructions_append.py`, `probes/wait_feedback_timing.py` and `code/tools/scripts/create_voice_samples.py` (FR-020)
  - Scripts: the two settings with the default `gpt-live-1`, and the words for the model from `voice_commands.py` in the probes. No new clip is created.
  - Documents: the introduction of each script names the settings.
  - Tests first in `code/tools/tests/test_probes.py`: without the settings, the start is the one of today; with them, it has the deployment and no `<|SpawnThinking|>`. The same start for the voice samples in `code/backend/tests/unit/test_create_voice_samples.py`.
  - Merge `main`, adapt to #583 and #581 if they are in it (plan, *The words for each model*), and run all tests of [quickstart.md](quickstart.md).
  - Check: the tests of [quickstart.md](quickstart.md) pass, and `git diff origin/main -- code/infra/environments` is empty.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-009 to FR-012, SC-003 | T001, T002 |
| FR-003, FR-004, FR-019 | T002 |
| FR-001, FR-002, FR-005 to FR-007, SC-002, SC-004 | T003 |
| FR-008 | T004 |
| FR-018 | T001, T003, T004 |
| FR-020 | T005 |
| SC-001 | T001, T002, T003 |

The tasks run in this order. The words come first, so that no commit can start a later model with the wrong ones.
T003 needs the settings of T002, T004 needs the addresses of T003, and T005 needs the words of T001. None can run in
parallel, because they share files or build on each other.
