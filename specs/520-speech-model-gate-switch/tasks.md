# Tasks: int · A model for speech, and the release gate as a switch

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the contract](contracts/environment-values.md)

Each task is one pushed commit with its tests first, and leaves every environment as it is. Neither task changes a
file below `code/infra/environments`. Results go into the ledger history (`gates.py log`), never into this file.
There is no setup and nothing shared to build first.

## Phase 1: User Story 1 — Add a model for speech (P1)

**Goal**: The operator adds the model with a few lines and takes it out again. **Independent test**: plan with and without the value, and read the status in both cases.

- [X] T001 [US1] Add the speech model from the environment file to the console's status, with the fields `app_environment.model.audio.deployment`, `app_environment.model.audio.model`, `app_environment.model.audio.version`, `app_environment.model.audio.sku` and `app_environment.model.audio.capacity` as in [data-model.md](data-model.md) and the names and refusals of [the contract](contracts/environment-values.md) (FR-001 to FR-005, FR-010 to FR-012)
  - Terraform: the optional deployment after `live`, without automatic upgrades, in `code/infra/terraform/modules/model-access/` (`main.tf`, `variables.tf`, `outputs.tf`, `README.md`); the value and the runtime's setting in `code/infra/terraform/app_environment/` (`variables.tf`, `model_access.tf`, `container_apps.tf`).
  - Delivery and checks: the one deletion in `code/tools/scripts/terraform_delivery.py`, the group in `code/tools/scripts/validate_environment.py`, and the setting and the named deployment in `code/tools/scripts/check_environment.py`.
  - Applications: the setting in `code/backend/src/caller_runtime/settings.py`, handed over in `live.py` and `composition.py` beside it to the status in `api/status.py`; the entry in `code/management/management_app/adapters/runtime_status_client.py`.
  - Documents: the model of `int`, the platform review of #273 before switching it on, how to switch it on, taking it out, changing its name and its retirement in `docs/runbooks/platform.md`; the deletion in `docs/runbooks/terraform-delivery.md`; the status in `docs/conversation-endpoints.md`; the third deployment where `docs/environments.md` and `docs/runbooks/environment-bring-up.md` name the other two.
  - Tests first, one for each behavior and none for each field: plans with and without the value, and one with the name of `text`, in `code/infra/terraform/modules/model-access/tests/model_access.tftest.hcl` and `code/infra/terraform/app_environment/tests/composition.tftest.hcl`; delete, replace in both orders, and delete of `text` and `live` in `code/tools/tests/test_terraform_delivery.py`; the value present, absent and with a used name in `test_validate_environment.py`, present and missing after a deployment in `test_check_environment.py`, and the setting's name in `test_application_settings_contract.py` beside it; the setting valid, invalid and missing in `code/backend/tests/unit/test_live_settings.py`; the status with and without the entry in `code/backend/tests/contract/test_status_endpoint.py`, and accepted, malformed and missing in `code/management/tests/contract/test_status_api.py`.
  - Check: the tests of [quickstart.md](quickstart.md) pass for these files, `verify_terraform.py check` passes (`docs/development-setup.md`), and `git diff origin/main -- code/infra/environments` is empty.

## Phase 2: User Story 2 — Require a passed quality run (P1)

**Goal**: The operator requires the result, and only a draft that passed goes live. **Independent test**: plan with the value, start the console with the resulting settings, and publish with and without a passed run.

- [X] T002 [US2] Add the release gate from the environment file to the real console, with `app_environment.application.quality_gate_required` and the values it needs, `app_environment.evaluation.enabled`, `app_environment.data_store.drafts_enabled` and `app_environment.application.management_shell`, as in [data-model.md](data-model.md), and the refusals of [the contract](contracts/environment-values.md) (FR-006 to FR-012)
  - Terraform: the value, one validation for each condition and the console's setting in `code/infra/terraform/app_environment/` (`variables.tf`, `container_apps.tf`).
  - Checks: the value and the missing condition in `code/tools/scripts/validate_environment.py`, and the setting in `code/tools/scripts/check_environment.py`.
  - Console: the start in `code/management/management_app/settings.py`; the requirement for the draft writer and the gate, and the check that both agree, in `code/management/management_app/composition.py`.
  - Documents: the setting, what it needs, the new fingerprint, publishing without a draft, the reviews of #273, and switching it on and off in `docs/configuration-guide.md` and `docs/runbooks/platform.md`. Replace the sentences that say that Terraform doesn't know the setting and no deployed console can require the result.
  - Tests first: plans with `true`, `false` and without the value, and the refused combinations, in `code/infra/terraform/app_environment/tests/composition.tftest.hcl`; the same combinations in `code/tools/tests/test_validate_environment.py`; the setting in `test_check_environment.py` and `test_application_settings_contract.py` beside it.
  - Tests first in `code/management/tests/unit/test_live_settings.py`: the gate starts with evaluation, drafts and the v2 console, and is refused with the reason of today when one is missing. The row of the existing test that expects a refusal with all of them changes. The approval stays refused. The fingerprint changes with the gate and only then.
  - Tests first in `code/management/tests/integration/test_live_drafts.py`, against the real composition with the gate: a draft is refused before its run and published after it passed; a direct publish is refused; a writer and a gate that disagree stop the start.
  - Merge `main`, and run all tests of [quickstart.md](quickstart.md).
  - Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` (`docs/testing.md`) and the tests of [quickstart.md](quickstart.md) pass, and `git diff origin/main -- code/infra/environments` is empty.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001 to FR-005, SC-002 | T001 |
| FR-006 to FR-009 | T002 |
| FR-010 to FR-012, SC-001, SC-003, SC-004 | T001, T002 |

T002 comes after T001, because both edit the same Terraform files, checks and tests. Each story works without the
other, and T001 alone is already useful for #356 and #373.
