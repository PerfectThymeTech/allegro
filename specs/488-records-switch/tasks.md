# Tasks: Switch conversation records on, with a way back

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/environment-values.md](contracts/environment-values.md)

Each task is one pushed commit. T002 describes what T001 builds, so they run in this order. Merge `main` before
T001 and before the last push. Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: User Stories 1, 2 and 3 — Two values, with a way back, for `int` only (P1)

**Goal**: One value for the storage, one for recording, and no other environment can have either. **Independent test**: plan the four combinations, switch off after an apply, and check made-up environment files.

- [ ] T001 [US1] [US2] [US3] Split the value in `code/infra/terraform/app_environment/variables.tf`, `data_store.tf` and `monitoring.tf` by the plan's section "Terraform", and extend `settings_complete` in `code/tools/scripts/check_environment.py` by the contract. Correct the texts about switching off in `code/infra/terraform/modules/data-store/` (`main.tf`, `variables.tf`, `README.md`) and `code/infra/terraform/modules/monitoring/` (`variables.tf`, `README.md`).
  - Tests first in `code/infra/terraform/app_environment/tests/composition.tftest.hcl`: the four combinations of `records_storage_enabled` and `records_enabled` in [data-model.md](data-model.md), with the refusal through `expect_failures`. Then an apply with both on, a plan with recording off and a plan with recording on again, as in R2 of [research.md](research.md). The run `metadata_requires_explicit_opt_in` becomes one of the four.
  - Tests first in `code/tools/tests/test_check_environment.py`: `int` passes with both values on, with storage only and with `null`. It fails for each of the first three rows of the contract, and the message holds no value. The existing test that sets only `records_enabled` gets the storage value too.
  - Tests first in `code/tools/tests/test_application_settings_contract.py`: `test_all_reviewed_environments_leave_conversation_metadata_off` allows both values in `int` only, and made-up files prove each refusal of the contract.
  - Unchanged: `container_apps.tf`, the `moved` blocks, `prevent_destroy`, the role's actions and scope, and every file under `code/infra/environments/`. The test that guards the protection, `code/tools/tests/test_cosmos_contract.py`, still passes.
  - Check: the first two commands of [quickstart.md](quickstart.md) pass. Read two verbose test plans once: switching off gives 1 to change, 0 to add and 0 to destroy, and the plan with both values missing is the same as on `main`. Take the storage value back in a scratch copy after an apply: Terraform refuses with "Instance cannot be destroyed".

## Phase 2: User Stories 1 and 2 — The runbook, and proof (P1)

**Goal**: The owner of `int` can do it all with the runbook alone. **Independent test**: follow the runbook against the two values, the checks and the alert of T001.

- [ ] T002 [US1] [US2] Shorten `docs/runbooks/conversation-records.md` by the plan's section "Runbook", with the table of [data-model.md](data-model.md) first. It says: the agent's reviews of privacy and security, recorded in #287 against the exact revision, are the first step, and an agent does them; the reviews by another person and the latency comparison are due before other people or real callers; `193448c` is the oldest runtime image to go back to; what expires, is missing or can be lost when recording is off.
  - Correct `docs/architecture.md`, `docs/security.md`, `docs/runbooks/text-history.md` and `docs/runbooks/monitoring.md` where they say that records are off everywhere or link to a heading that is gone.
  - Check: search `docs/` and `code/infra/` for `conversation-records.md#` and compare each link with the headings of the runbook: all exist. Search `docs/` for sentences that say that no environment can have records on: none is left. Then `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `ci.py test` (`docs/testing.md`) pass from the repository root.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001 to FR-009, SC-001, SC-002, SC-003 | T001 |
| FR-010, FR-011, FR-012, SC-005 | T002 |
| FR-013, SC-004 | T001, T002 |
