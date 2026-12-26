# Tasks: Private evaluation services on Azure (increment 1)

Issue: #310, a sub-issue of #192. #192 stays open for the deferred scope.

Input: [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [contract](contracts/evaluation.md) and
[validation guide](quickstart.md). Paths are repository-relative. `[P]`
marks independent work within a phase. Principle IX requires tests first:
observe each new failure before implementing its behavior. All tasks need
human implementation approval. None applies, publishes or grants anything.

Record observed results in ledger history (`gates.py log`), not here.

**Retired tasks:** T001–T100 belong to the deferred execution design
([Session 2026-12-22](spec.md#session-2026-12-22)). Their list and code are
preserved at
[`97b17a90`](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/tasks.md).
Their IDs aren't reused.

## Phase 1: Setup

Goal: the net change contains only this increment.

- [X] T101 Restore every path outside `specs/192-azure-synthetic-evaluation/` and `code/infra/terraform/app_environment/` to `origin/main`, and delete the files that exist only in this branch, per plan: removal from the net diff. Check: `git diff --stat origin/main -- . ':!specs/192-azure-synthetic-evaluation' ':!code/infra/terraform/app_environment'` is empty.
- [X] T102 Restore `code/infra/terraform/app_environment/` to `origin/main`: delete `synthetic_app.tf`, `synthetic_control.tf` and the old synthetic tests, and restore `modules/private-endpoint/outputs.tf`, `variables.tf` and `outputs.tf`. Check: `terraform test` passes on the restored root.

## Phase 2: User Story 1 - Provision the private evaluation services (P1)

Goal: an optional object adds two private accounts and one deployment.
Checkpoint: absent object plans no change.

- [X] T103 [US1] Add failing runs to `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl`: `off_when_omitted`, `existing_omitted_state`, `provision_on_existing_state`, `enabled_resources`, `longest_label_accepted`, `reject_64_character_label`, `reject_shared_names`, `reject_fractional_capacity`, `reject_other_environment`, `reject_other_tier` and `reject_runtime_model_name`, per US1 and FR-001, FR-002, FR-006–FR-010.
- [X] T104 [US1] Add the typed optional `synthetic_evaluation` attribute and its validation rules to `code/infra/terraform/app_environment/variables.tf` per data-model.md.
- [X] T105 [US1] Add the two accounts, the deployment and the two `private-endpoint` module calls in `code/infra/terraform/app_environment/synthetic_evaluation.tf`, and the `evaluation_services` output and manifest endpoints in `outputs.tf`, per FR-024 and the contract. Check: the T103 runs pass.

## Phase 3: User Story 2 - Block provisioning without current evidence (P1)

Goal: missing, stale or insufficient evidence fails before any resource.

- [X] T106 [US2] Add failing runs: `reject_stale_evidence`, `reject_expired_evidence`, `reject_future_evidence`, `reject_catalogue_reference`, `reject_placeholder_owner`, `reject_sizing_older_than_evidence`, `reject_other_subscription`, `reject_other_model_evidence` (model, version and SKU each), `reject_other_language_evidence` (tier and language each), `reject_other_region`, `reject_global_storage`, `reject_insufficient_model_capacity`, `reject_insufficient_quota` and `reject_insufficient_language`, per US2, FR-004 and SC-002.
- [X] T107 [US2] Add `terraform_data.synthetic_evidence` with the plan-time and apply-time preconditions, and make both accounts depend on it, per FR-004 and data-model.md. Check: the T106 runs pass.

## Phase 4: User Story 3 - Hand over and remove the services (P2)

Goal: reviewed removal deletes exactly the evaluation resources.

- [X] T108 [P] [US3] Add the failing `teardown_by_removal` run, and failing tests to `code/tools/tests/test_terraform_delivery.py` whose names contain `removable`: the exact deletion of all six evaluation addresses passes without `destroy`; a partial set, a replacement of an evaluation resource, a create or update in the same plan, and another deletion each raise `terraform_destructive_plan_blocked`; per FR-025, SC-004 and the approval comment.
- [X] T109 [US3] Add the `REMOVABLE` address set to `code/tools/scripts/terraform_delivery.py` and accept, in `plan_changes`, only a plan that deletes exactly those six addresses and makes no other resource change, per the contract. Check: the T108 tests pass.

## Phase 5: Documentation

- [X] T110 [P] Document enabling, evidence, the output and teardown in `docs/environments.md`, and the deletion exception in `docs/runbooks/terraform-delivery.md`, per Constitution III and quickstart.md.

## Phase 6: Verification

- [X] T111 Run every command in [Offline checks](quickstart.md#offline-checks); all pass. Record the results with `gates.py log`.
- [X] T112 Run the [inactive comparison](quickstart.md#inactive-comparison) against current `origin/main`; no environment file sets the object and existing resources plan no change. Record the result with `gates.py log`.

## Phase 7: User Story 1 - Closed-schema correction (P1)

Goal: the object is closed, so a typo can't be dropped silently.

- [X] T113 [US1] Add failing runs to `code/infra/terraform/app_environment/tests/synthetic_evaluation.tftest.hcl` for missing, unknown and wrongly typed attributes at each level and for catalogue-prefixed owners and references. Then keep the attribute raw in `variables.tf`, in place of the typed attribute of T104, and check it against the closed schema in `synthetic_evaluation.tf`, per FR-001, FR-004 and data-model.md. Check: the new runs pass and defaults stay unchanged.
