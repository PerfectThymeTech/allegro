# Tasks: empty private storage for int

Only this [scope](spec.md) and [plan](plan.md) are up for approval.
No implementation before fresh human approval. No live operations.
Use the [prior checklist](https://github.com/PerfectThymeTech/allegro/blob/5d3a3e59bc3b3c46b9487f6f2db550c265f70fed/specs/119-evaluation-foundation/tasks.md)
for history, not progress credit. IDs are stable: T062 and T064 narrow
to storage; T065 is new. Earlier implementation tasks do not count
toward this increment. T056–T058, T060, T063 and control verification
move to #273. T059/T061 and service work remain with #119. T033 remains
unpassed under #252. Never copy approval from these histories.

## Phase 1: US1 — Reduce the mixed draft to empty storage

Test first in the same change. Keep this reduction atomic: the old
contract, imports, role map, application tests and CI registration depend
on one another. Do not push a broken intermediate tree.

- [X] T062 [US1] Implement only the [seven-resource allowlist](data-model.md) and [configuration contract](contracts/evaluation.md) after approval. Cover FR-023/034/036/037/038 and SC-009/018 in the same commit.
  - First update `code/infra/terraform/app_environment/tests/evaluation.tftest.hcl`, `modules/data-store/tests/data_store.tftest.hcl` and `modules/evaluation-storage/tests/storage.tftest.hcl` under that Terraform root. Assert exact empty and omitted footprints, private access, no expiry, no role targets, no workload outputs, unchanged legacy resources and rejection of invalid input. No positive grant or activation path.
  - Narrow `code/infra/environments/int/int.tfvars.json` and `code/infra/terraform/app_environment/{variables,evaluation,data_store,outputs}.tf` per `data-model.md` `app_environment.evaluation`, `evaluation.storage_account`, `environment_manifest.private_endpoints`. Remove the evaluation settings from `container_apps.tf` and `monitoring.tf`. Keep only storage and one private endpoint, not the workload controls.
  - In `code/infra/terraform/modules/data-store/{main,variables}.tf` implement `data-model.md` `data-store.evaluation_storage`. Preserve existing container keys and data roles; remove evaluation role definitions, grants and TTL. In `code/infra/terraform/modules/evaluation-storage/{main,outputs}.tf` retain new private storage only; remove lifecycle deletion and unnecessary grant outputs. Keep both module READMEs, pinned versions and provider locks consistent.
  - Align `code/tools/scripts/validate_environment.py` and `code/tools/tests/{test_validate_environment,test_cosmos_contract,test_application_settings_contract,test_check_terraform_structure,test_verify_terraform}.py`. Check raw inputs, no stale fields and no implicit role targets. Keep module discovery and existing application contract coverage.
  - Remove only this draft's additions in `code/evaluation/`, `code/contracts/evaluation.openapi.json`, `code/contracts/README.md`, `code/management/management_app/{adapters/evaluation,composition,fingerprint,live,settings}.py`, `code/management/tests/contract/test_evaluation.py` and `code/e2e/tests/{conftest,test_evaluation}.py`. Restore the original directory behavior and fake CLI in `code/infra/scripts/identity/Initialize-Identity.ps1` and `tests/{Evaluation.Tests,FakeAz}.ps1` there. No application, identity or data-processing delta against main.
  - Remove evaluation-specific registration from `code/tools/scripts/{audit_dependencies,check_publication,ci,test_images}.py` and corresponding `code/tools/tests/{test_evaluation_project,test_image_scans,test_management_profile,test_static_checks}.py`. Preserve all base build, isolation, publication, scan and test gates. Keep earlier work recoverable by commit; do not rewrite history.
  - Align `docs/{architecture,configuration-guide,containers,development-setup,environments,security,testing}.md` and `docs/runbooks/{evaluation,terraform-delivery}.md`. Include a storage boundary diagram, selection, limits, owner, cost and recovery. Remove instructions for absent features and repair cross-links in the same change.
  - Run `uv run --project code/tools --no-sync python code/tools/scripts/verify_terraform.py check` and the other [offline commands](quickstart.md#commands-and-evidence). Require passing storage tests and compare the net diff against current main. Expect only storage, tests, validation, related docs and this feature directory. No data-bearing, permission, application, shared workflow or expiry changes.

## Phase 2: US2 — Verify safe change handling

- [X] T065 [US2] After T062, exercise independent omitted, invalid, repeat, upgrade and rollback fixtures in `code/infra/terraform/app_environment/tests/evaluation.tftest.hcl` and `code/tools/tests/test_validate_environment.py` against the [proof matrix](quickstart.md#provisioning-proof-matrix). Verify existing settings, permissions, five base containers, TTLs and outputs remain unchanged. Prove no activation from stale inputs. Check mixed effects, uncertain access, missing cost bound and non-empty inventory against `docs/runbooks/evaluation.md`; reject routine treatment without performing a deletion or live inspection. Run the same offline checks; expect no drift or destructive operation (FR-034/036/037/038, SC-018/020).
  - Run `uv run --project code/tools --no-sync python code/tools/scripts/ci.py check` and the [native checks](quickstart.md#commands-and-evidence); expect all rejection cases to pass, not a failing validation job.

## Phase 3: Delivery checks

**T064 path correction:** Use [the #281 quickstart](quickstart.md)
(`specs/281-evaluation-storage/quickstart.md`). The #119 path in the
approved task below predates the split and is historical only.

- [X] T064 After T062 and T065, run `specs/119-evaluation-foundation/quickstart.md` and compare the full branch with the latest base. Reconcile `docs/architecture.md`, `docs/environments.md` and `docs/runbooks/evaluation.md` with the verified storage footprint and separately owned follow-up. Require all existing tests and scans, no broken links, no unapproved effect and no false claim of live evidence. Block merge on drift, missing reviews or a closing association that would close #119 (FR-038, SC-009/018/020).
  - Run `uv run --project code/tools --no-sync python code/tools/scripts/verify_docs.py` per the [validation guide](quickstart.md#commands-and-evidence); require successful diagram rendering and link validation.

Execute sequentially. Record observations in ledger history or the PR,
not here. A failure, uncertain isolation or conflict with a later change
stops the affected work; never weaken checks to make it pass.
