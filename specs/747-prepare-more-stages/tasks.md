# Tasks: Prepare more stages and share what can be shared

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here. Each
check comes from [quickstart.md](quickstart.md). `code/infra/environments/` doesn't change, and the
Terraform files together get at most 200 new lines without tests.

## Phase 1: User Story 2 - Share through values (P1)

**Goal**: A test stage can use the state account and the zones of `int`, and `int` plans as before.

**Independent test**: Terraform plans with mocked providers for `int`, for a sharing and for a separate stage.

- [X] T001 [US2] Let a test stage keep its state in the account of `int` in `code/infra/terraform/modules/state-backend/main.tf`, `code/infra/terraform/modules/state-backend/variables.tf`, `code/infra/terraform/state/state_backend.tf`, `code/infra/terraform/state/variables.tf`, `code/infra/terraform/app_environment/main.tf` and `code/infra/terraform/app_environment/variables.tf` (FR-002, FR-004, FR-005, FR-007)
  First add plan-only runs. In `code/infra/terraform/modules/state-backend/tests/state_backend.tftest.hcl` and `code/infra/terraform/state/tests/state.tftest.hcl`: without `OwnerState.shared_with` there is no further container and right; with `tst` there are exactly `tfstate-tst` and `tfplans-tst`, each with one right for each identity on the container and none on the account; `prd` as a key, the value in the file of another stage than `int`, an identity in both `dev` and `tst`, and a writer of `int` in other letter case are refused. In `code/infra/terraform/app_environment/tests/composition.tftest.hcl`: the state of `bootstrap` is read from `tfstate` without `state.container_name`, and from the named container with it. Then build part 1 of the plan with the rules of `data-model.md` for `OwnerState.shared_with`, and describe the values in `code/infra/terraform/modules/state-backend/README.md`.
  Check: `uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check` passes. Step 3 of `quickstart.md` gives identical plans of `int` for `state` and `app_environment`.
- [X] T002 [US2] Let a test stage use the private DNS zones of `int` in `code/infra/terraform/modules/private-dns/main.tf`, `code/infra/terraform/modules/private-dns/outputs.tf`, `code/infra/terraform/modules/private-dns/variables.tf`, `code/infra/terraform/bootstrap/private_dns.tf` and `code/infra/terraform/bootstrap/variables.tf` (FR-003, FR-004, FR-005, FR-008)
  First add plan-only runs to `code/infra/terraform/modules/private-dns/tests/private_dns.tftest.hcl` and `code/infra/terraform/bootstrap/tests/composition.tftest.hcl`: without `Bootstrap.shared_private_dns_resource_group_id` the ten zones and links keep their names; with it there is no zone, ten links with the ending `-tst`, and all ten IDs in the output are in the given group; `int` and `prd` with the value, and a text that is no resource group ID, are refused. Then build part 2 of the plan with the rules of `data-model.md` for `Bootstrap.shared_private_dns_resource_group_id`, and describe the values in `code/infra/terraform/modules/private-dns/README.md`.
  Check: the command of T001 passes, and the comparison of T001 is identical for `bootstrap` too. Step 4 of `quickstart.md` counts at most 200 new lines in all `.tf` files together (SC-005).
- [X] T003 [US2] Accept allowed and refuse other sharing in `code/tools/scripts/validate_environment.py`, `code/tools/scripts/terraform_delivery.py` and `code/tools/scripts/check_environment.py` (FR-005, FR-006, FR-007, FR-008)
  First add tests. In `code/tools/tests/test_validate_environment.py`: one table with every row of `contracts/stage-files.md`, a stage that shares only the account and one that shares only the zones, a file without `state` and one with `null`, a text, a number and a list there, `writer_principal_ids` that is no list, the real files without a finding, and no real file that uses a sharing value. In `code/tools/tests/test_terraform_delivery.py`: the values for `app_environment` include the container, also in `test_each_root_receives_only_the_environment_and_its_own_object`, the `state` root of a sharing stage is refused, a plan and an apply of a sharing stage never ask for the settings of the account and stop when one of its two containers is public, and `int` still stops when a setting of the account is wrong. In `code/tools/tests/test_check_environment.py`: a sharing stage passes with two different keys and without a question to Azure, fails with equal keys, and `int` is checked as before. Then build part 3 of the plan with the rules of `data-model.md` for `OwnerState.shared_with`, `SharingState.shared_from`, `SharingState.resource_group_name`, `SharingState.storage_account_name`, `Bootstrap.shared_private_dns_resource_group_id`, `Backend.container_name` and `Backend.key`.
  Check: `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_validate_environment.py code/tools/tests/test_terraform_delivery.py code/tools/tests/test_check_environment.py` passes; the new cases fail without the change. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.

## Phase 2: User Story 4 - A checked example (P2)

**Goal**: The files of a stage `tst` are checked on every pull request and can't be deployed.

**Independent test**: The checks with the example beside the real `int`.

- [ ] T004 [US4] Add the example in `code/infra/examples/tst/tst.tfvars.json`, `code/infra/examples/tst/bootstrap.azurerm.tfbackend.json` and `code/infra/examples/tst/app_environment.azurerm.tfbackend.json` (FR-011)
  First add tests to `code/tools/tests/test_validate_environment.py`: the example is accepted in a copy of `code/infra/environments` and refused there after one wrong change; no GUID of the file of `int` occurs in it, except the subscription in the reference to the zones, so also none of its app registrations or groups; Console v2, quality checks, recordings and public access are off. In `code/tools/tests/test_terraform_delivery.py`: `load_inputs` refuses `tst` in the real tree. In `code/infra/terraform/bootstrap/tests/composition.tftest.hcl` and `code/infra/terraform/app_environment/tests/composition.tftest.hcl`, one plan each reads the example. Then add the files as part 4 of the plan describes, and the folder to `docs/repository-layout.md`.
  Check: the commands of T001 and T003 pass.

## Phase 3: User Story 1 - Know what stages share (P1)

**Goal**: One document answers the four questions for each resource.

**Independent test**: Every resource of `int` has one row with four answers.

- [ ] T005 [US1] Write the decisions in `docs/stages.md` and link them from `docs/environments.md` (FR-001, FR-009, FR-012)
  The document has the picture of the plan; the prices of the zones (5 USD a month for each stage) and of the state storage (0.0392 USD per GB and month) at the top, because they decide what is worth sharing; one row for each resource with shared or not, why, the cost for each stage in a month and what happens to the others if it fails; what each proposal of the issue means for the constitution and the security; the risks of "What sharing opens up" in the plan; and how stages fit with moving a version (#721): what moves, what stays, and which features stay off outside `int` until their reviews are done. Every price has region, date and what it leaves out.
  Check: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes. Every resource type in the plans of `int` belongs to a row, and each price was looked up in the price list of Azure.

## Phase 4: User Story 3 - Set up a stage without asking (P2)

**Goal**: One checklist leads from the decision to a running stage.

**Independent test**: An independent reader goes through it with the example.

- [ ] T006 [US3] Write the checklist in `docs/stages.md` and link it from `docs/environments.md`, `docs/runbooks/environment-bring-up.md`, `docs/runbooks/terraform-state.md` and `docs/runbooks/terraform-delivery.md` (FR-010, FR-012)
  Every step has what to fill in or do, who does it, what it needs, how long it takes and how to see that it worked. For a sharing stage it starts with the reviews of the owner and the proofs that are due first, for `tst` in #769. It covers the two ways (sharing and own), the entry in the file of `int` before the first run, the rights on storage and zones with who grants them and the command for the own role of Q8, the app registrations and the group of users, which the checks don't compare between stages, the GitHub environment with `TF_PLAN_CONTAINER`, copying the example, the order of the roots, the image, the checks, and taking a stage down with the lock and the links. It links to runbooks for commands that they already have. Durations come from real workflow runs of `int`, and all others are marked as estimates. The runbooks get only the facts that differ for a sharing stage: in `environment-bring-up.md` these are `TF_PLAN_CONTAINER` with `tfplans-<stage>`, no step *State*, links instead of zones in `bootstrap`, and the teardown.
  Check: the command of T005 passes. An independent review agent without a part in the work goes through the checklist with the example and has no open question; its questions are fixed in the document first (SC-004).

## Dependencies and execution order

T002 follows T001, because both use the same tests and checks. T003 follows T002, T004 follows T003,
T005 follows T004 and T006 follows T005. Every push is valid alone: no file uses the new values, and
Terraform refuses them for other stages from the task that adds them. Project checks must be green
before the merge. A maintainer plans `int` after it (SC-002).
