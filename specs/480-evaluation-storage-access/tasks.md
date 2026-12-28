# Tasks: int · Let the console use the evaluation storage

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the contract](contracts/evaluation-switch.md)

Each task is one pushed commit with its tests first. Terraform providers are mocked in all tests, and nothing
is deployed. No task sets the value in an environment file or edits `specs/004-int-environment-setup/`.
Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: User Story 3 — Old runs disappear, the library stays (P1)

**Goal**: The run counter is ready for the expiry. **Independent test**: start two runs and read the stored counter.

- [X] T001 [US3] Store the run counter so that it never expires, in `_Counter` of `code/management/management_app/adapters/evaluation_run_store.py`: `counter.ttl` as defined in `data-model.md` under "Run counter". Other records get no expiry of their own (FR-009, FR-011)
  - Tests first in `code/management/tests/integration/test_evaluation_runs.py`: the counter has the mark after the first and after a later start; a counter stored without it is read, counts on and gets it; a run, an answer and a result have no `ttl`.
  - Check: `uv run --locked pytest tests/integration/test_evaluation_runs.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 2: User Stories 1, 2 and 4 — Switch on, off and leave as it is (P1, P2)

**Goal**: One value plans everything, and taking it out plans the way back. **Independent test**: compare the plans without the value, with it, and after taking it out.

All three stories are one switch, so they are built together.

- [X] T002 [US1] Add the switch: the rules of `evaluation.storage_account` and `evaluation.enabled` in `data-model.md`, in `code/infra/terraform/app_environment/variables.tf` and in `check_evaluation` of `code/tools/scripts/validate_environment.py`; the local and the Blob grant in `code/infra/terraform/app_environment/evaluation.tf`; the three Cosmos DB grants in `code/infra/terraform/app_environment/data_store.tf`; the setting and the order in `code/infra/terraform/app_environment/container_apps.tf`; the expiry and the allowed names in `code/infra/terraform/modules/data-store/main.tf` and `code/infra/terraform/modules/data-store/variables.tf`, described in `code/infra/terraform/modules/data-store/README.md` and `code/infra/terraform/modules/evaluation-storage/README.md`; and the third exception of [plan.md](plan.md), "Switching off through the pipeline", in `code/tools/scripts/terraform_delivery.py` with its paragraph in `docs/runbooks/terraform-delivery.md` (FR-001 to FR-011, FR-013)
  - Two existing tests forbid the switch and are replaced by the stricter ones below: `test_evaluation_storage_has_no_workload_grants_or_expiry` keeps its checks of the storage and of the account's role definitions, and now names the one Blob grant that is allowed; `test_no_environment_sets_the_optional_storage` becomes the check of the settings contract. Every other existing evaluation test stays unchanged and passes, which proves that the plan without the value is the one of today.
  - Tests first in `code/infra/terraform/app_environment/tests/evaluation.tftest.hcl`: `enabled = false`, switching on after an apply, and switching off after an apply; the exact address, role, identity and scope of each grant and the exact setting; nothing for the runtime; every refused row of [the contract](contracts/evaluation-switch.md). In `code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl`: the expiry of all three containers on and off, and the names refused for the runtime and while the switch or the storage is off.
  - Tests first in `code/tools/tests/test_validate_environment.py`: the plan with `false` is the one without the value, the plans for on and off have exactly the changes of [quickstart.md](quickstart.md), and the validator refuses the same rows. In `code/tools/tests/test_check_terraform_structure.py`: the grants are only for the console, and the console waits for the Blob grant, both private endpoints and the data store.
  - Tests first in `code/tools/tests/test_terraform_delivery.py`: the plan that switches off is accepted with all four grants and with only some; replacing one, deleting one together with any other resource, and one together with the private evaluation services are refused.
  - Tests first in `code/tools/tests/test_application_settings_contract.py`: only the switch sets `CALLER_EVALUATION_STORAGE`, and no file in `code/infra/environments` has `enabled` in its `evaluation` object, or the setting.
  - Check: `verify_terraform.py check` and the four `code/tools` test files of [quickstart.md](quickstart.md) pass from the repository root. Without a local Terraform, the `terraform` job of `Project checks` is the proof for the first.

## Phase 3: Documents and proof

- [ ] T003 Describe the switch, its expiry, the way back and the reviews that are due in #273 first, as listed under "Documents" in [plan.md](plan.md): `docs/configuration-guide.md`, `docs/runbooks/evaluation.md`, `docs/environments.md`, `docs/runbooks/platform-security.md`, `docs/runbooks/image-publishing.md`, `docs/security.md`, and `docs/architecture.md` with the diagram of the plan and a link to it from the evaluation runbook. Merge `main` and run all checks (FR-008, FR-010, FR-012, FR-013)
  - Search `docs` for sentences that say the evaluation storage has no access, setting or expiry. Expected: none is left that is wrong with the switch.
  - `git diff origin/main -- code/infra/environments` is empty.
  - Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` (`docs/testing.md`) and the tests of [quickstart.md](quickstart.md) pass.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001 to FR-007, SC-001 to SC-005 | T002 |
| FR-008, FR-010, FR-013 | T002, T003 |
| FR-009, FR-011 | T001, T002 |
| FR-012 | T003 |
| SC-006 | T001 |

## Order

T001, T002, T003. T001 comes first, so that no commit has the expiry without the counter's mark. T003 describes
what T002 built. None of them runs in parallel. The first useful result is T001 with T002.
