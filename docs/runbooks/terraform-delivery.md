# Terraform delivery

How an environment's three deployments are planned, reviewed and applied. The pipeline never applies anything
it has not planned, and no run uses a stored credential.

## Roots

| Root | Workflow | Holds |
|------|----------|-------|
| `state` | `terraform-state.yml` | The state storage (created first by `state-create`, see [Terraform state](terraform-state.md)) |
| `bootstrap` | `terraform-bootstrap.yml` | Virtual network, default network security group, route table, private DNS zones |
| `app_environment` | `terraform-app-environment.yml` | Container Apps environment and both apps, data store, vault, permit key, secrets, monitoring, model access |

Each workflow is a manual `workflow_dispatch` caller of the reusable
[terraform-deploy.yml](../../.github/workflows/terraform-deploy.yml). Inputs: `environment`, `apply_changes`,
`expect_no_changes`, and for `bootstrap` and `app_environment` also `destroy`. `apply_changes` is off by
default: without it, nothing is deployed and the run is still green.

## What a run does

```mermaid
flowchart TD
    Start["workflow_dispatch on main"] --> Check["Validate environment files and the variable slice"]
    Check --> Guard["Verify the protected plan environment"]
    Guard --> Login["Azure login with OIDC"]
    Login --> Plan["terraform plan, saved to the tfplans container with a hash and change count"]
    Plan --> Summary["Job summary: numbers, addresses and names of changed settings"]
    Plan --> Review["Reviewer reads the job summary and the private plan"]
    Summary --> Review
    Review --> Approve["Required reviewer approves the apply environment"]
    Approve --> Apply["Apply only the saved plan whose hash matches"]
    Apply --> Verify["app_environment: environment check, result in the job summary"]
```

- **Variable slice.** Each root receives only the `environment` object and its own object (the app root also its
  state coordinates), written to a temporary file outside the repository and removed afterwards.
- **Plan.** The plan is stored privately in the `tfplans` container with a manifest that binds it to the commit,
  the run, the inputs and a one-day window. The workflow prints the hash and the number of changes, never the plan.
- **Job summary.** Before the apply job is approved, the page of the run shows [what the plan changes](#what-the-job-summary-shows),
  without any value.
- **Apply.** The apply job downloads the stored plan, checks the hash, the manifest and the inputs, and applies
  that exact plan. Nothing is re-planned. A deletion in a plan is blocked unless the plan was created with
  `destroy`. There are seven exceptions:
  - the replacement of the text model deployment
    (`module.model_access.azurerm_cognitive_deployment.text`): a model change renames it, and Azure can only
    replace a deployment to rename it;
  - the deletion of the [speech model](platform.md#speech-model)
    (`module.model_access.azurerm_cognitive_deployment.audio[0]`), when `app_environment.model.audio` is taken out,
    also next to creates and updates. Replacing it stays blocked;
  - the deletion of the [fast text model](platform.md#fast-text-model)
    (`module.model_access.azurerm_cognitive_deployment.text_fast[0]`), once `app_environment.model.text_fast` is taken
    out, also next to creates and updates. The check reads the file's values from the plan: while they name the model,
    or can't be read, its deletion stays blocked. Replacing it stays blocked too;
  - the deletion of a [voice deployment](platform.md#voice-model) that isn't in use
    (`module.model_access.azurerm_cognitive_deployment.live[0]` or `.live_alternate[0]`), also next to creates and
    updates. The check reads `CALLER_LIVE_DEPLOYMENT` and `CALLER_LIVE_MODEL` of the runtime from the plan, before and
    after; without both, `gpt-live-1` is in use. A deployment that is in use before or after stays blocked, and so
    does every deletion if only one of the two is there, or one is doubled, empty or unknown. Replacing one stays
    blocked too. A new address in the state, such as the move to `live[0]`, is no change;
  - the [evaluation services teardown](../environments.md#private-evaluation-services): a plan that deletes
    exactly the six evaluation addresses (`terraform_data.synthetic_evidence[0]`, both
    `azurerm_cognitive_account.synthetic` accounts, `azurerm_cognitive_deployment.synthetic[0]` and both
    `module.synthetic_endpoint` private endpoints) and creates, updates, replaces or deletes no other
    resource. A subset of them, a replacement of one of them, or any other change in the same plan stays
    blocked with `terraform_destructive_plan_blocked`. Plan and apply both check it;
  - the console's four grants on the evaluation storage: removing `app_environment.evaluation.enabled`
    [switches it off](evaluation.md#switch-it-off) and deletes
    `module.data_store.azurerm_cosmosdb_sql_role_assignment.this` for `management/evaluation-control`,
    `management/evaluation-records` and `management/evaluation-audit`, and
    `azurerm_role_assignment.evaluation[0]`. All or some of them may go, also next to creates and updates.
    Replacing one of them, or deleting the storage itself, stays blocked;
  - two objects of the monitoring, also next to creates and updates: the former latency alert
    (`module.monitoring.azurerm_monitor_scheduled_query_rules_alert_v2.this["latency"]`), and the
    [budget for the models](monitoring.md#cost-warning-for-the-models)
    (`module.monitoring.azurerm_consumption_budget_resource_group.models[0]`), when
    `app_environment.monitoring.monthly_model_budget` is taken out. Both hold no data. Replacing one of them, or
    deleting any other alert, stays blocked.
- **Failure.** A failed step prints `terraform_delivery_failed` with a fixed `reason` code, for example
  `terraform_destructive_plan_blocked`, and never the tool output.
- **Check.** After an `app_environment` apply the job runs `check_environment.py` against the
  `environment_manifest` output and fails when a check fails.

## What the job summary shows

The `plan` job starts its summary with one line such as "9 to add, 5 to change, 0 to destroy". Compare it with
the numbers that the pull request announced. Then it shows:

- how many objects are replaced. Each counts as one to add and one to destroy;
- how many outputs change, without their names;
- the address of every object that is destroyed, replaced, added or changed, in this order. Objects that are only
  read or stay the same are not listed;
- for a changed object, the names of the settings that change, for example `backup, tags`. A setting whose new
  value is known only after the deployment counts as changed. If no name follows the address, Terraform updates
  the object without a visible difference.

The run is public, so the summary never shows a value, the name of an output or a name from inside a setting, such
as the key of a tag. Read those in the private plan, which stays the authority for the approval.

The number `changes` in the log is a different one: it adds objects and outputs and counts a replacement once.

A plan that is stopped because of its changes shows the same, with a second line "Stopped:" and the reason code. It
was not stored and can't be applied. If the plan can't be interpreted, only that line appears. The numbers are always
complete. If the list is too long for GitHub, the last line says how many addresses are left out.

If a value ever appears in the summary, delete the workflow run, which removes its summary. If the value is a
secret, replace it. Then revert the change that made it visible.

## Protection

One GitHub environment exists per deployment environment, named exactly like it (`int`). The plan and apply
jobs of every root run in it, so the deployment identity (a user-assigned managed identity) needs one federated
credential with the subject `repo:PerfectThymeTech@98260977/allegro@1430241032:environment:<env>`
(see [Move to the PerfectThymeTech organization](#move-to-the-perfectthymetech-organization)). GitHub puts the
owner ID (98260977) and the repository ID (1430241032) into the subject next to the names. `Set-DeploymentFederation.ps1` adds or
removes it. The rule asks for another person to approve the plan job and, after reading the job summary
and the plan, the apply job, and while one person maintains the repository, that person starts the run and
approves both as administrator (reviews by other people:
[#297](https://github.com/PerfectThymeTech/allegro/issues/297)). The delivery script
verifies that the environment exists and, for an apply, that review is
required and self-review is prevented; it also requires the `main` branch to be protected. Workflows run only
from `main`, only on manual dispatch, and use short-lived OIDC tokens (`id-token: write`, `contents: read`). No
long-lived secret authenticates to Azure.

The workflows and the delivery script check the repository by its ID (`github.repository_id == '1430241032'`,
`GITHUB_REPOSITORY_ID`), which stays the same when the repository is renamed; a fork has another ID and never
deploys. The script builds the GitHub API addresses for the branch and environment checks from
`GITHUB_REPOSITORY` (`owner/name`, validated before use), so they follow the current name.

The `MANAGEMENT_SIGNIN_SECRET` environment secret is passed only to the `app_environment` root, as a sensitive
variable through the environment, and is never printed.

## Repeat and drift checks

For `int` also verify the [evaluation storage boundary](evaluation.md).
Without its switch, no new rights, data, deletion or workload changes are part of that selection.
Stop on any unexpected effect or missing isolation and cost evidence.

`expect_no_changes: true` fails the plan when it contains any change. Run it after an apply to prove that a second
run changes nothing, and periodically to find drift.

## Teardown

`destroy: true` plans the removal of `app_environment` or `bootstrap` and still needs the protected apply. It is
refused for `state`. Remove `app_environment` before `bootstrap`.

## Administrative steps

Steps outside Terraform, each documented, owned and verified (Constitution Principle VIII). Every step listed here
meets this checklist:

- **Administrative script** (a prerequisite Terraform cannot or should not perform, such as directory objects and role
  grants that need elevated directory rights, or the one-time creation of the remote state storage):
  - a version-controlled, reviewed script that shows exactly how the task is done, so it can be handed to the
    administrators who hold the rights;
  - idempotent, with a preview mode that changes nothing;
  - states the rights, inputs, failure behavior and recovery steps it needs, and prints the identifiers the Terraform
    configuration consumes;
  - creates or manages no resource that Terraform can manage, and follows Principle II for any secret it handles;
  - has automated tests (Principle IX).
- **Manual rollback step** (a one-time data-plane step during a rollback, such as deleting a stored item that an
  earlier release cannot read):
  - the rollback runbook documents its preconditions, exact steps, verification and owner;
  - it creates, changes or deletes no infrastructure that Terraform manages, and follows Principle II for any secret it
    touches;
  - it needs no script.

Neither kind is an alternative infrastructure-as-code tool. Each is listed below with its owner.

| Step | When | Owner | Runbook |
|------|------|-------|---------|
| Create the remote state storage (`terraform_delivery.py --operation state-create`) | Once per environment, before the first bootstrap; the only operation allowed to use local state | Platform owner | [Environment bring-up: state](environment-bring-up.md#3-state) |
| Create the directory objects and sign-in secret (`Initialize-Identity.ps1`, preview with `-WhatIf` first) | Once per environment after the bootstrap, and with `-Phase redirect` after the app environment exists | Directory administrator | [Environment bring-up: bootstrap, then identity](environment-bring-up.md#4-bootstrap-then-identity) |
| Delete the test authority item `browser-test-authority-v1` | Only to roll the runtime back past feature 008 (authority 1.1.0), with no test active | Platform owner | [Runtime rollback across authority 1.1.0](scaling.md#runtime-rollback-across-authority-110) |
| Add or remove the deployment identity's federated credential (`Set-DeploymentFederation.ps1`) | Before and after a repository rename or move to another owner | Repository owner (Managed Identity Contributor on the deployment identity) | [Renaming the repository](#renaming-the-repository) |
| Copy the int-pinned tags without changing digests. For a mirror, run `ci.py prepare` first, then use `--no-sync`; for CI or the public index, use `--locked`. Check Buildx in the temporary Docker session before running `copy_int_images.py`. | Once, after the first successful public publication under `ghcr.io/perfectthymetech/allegro/*` and before the next int deploy | Maintainer with read access to the sources and both destinations for preview. Only `--apply` also requires write access to both destination packages. | [One-time copy of the int tags](image-publishing.md#one-time-copy-of-the-int-tags) |

## Renaming the repository

The workflows and the delivery script are guarded by the repository ID, so they keep working after a rename or a
move to another owner. Container images are published under `ghcr.io/perfectthymetech/allegro/*`
([image publishing](image-publishing.md)). Only the federated credential names the owner and the repository, so
each rename or move needs a new one. Without it, a deployment can't sign in to Azure.

The script previews without `-Apply`, changes nothing when the credential already matches (or is already gone),
stops with exit code 1 when a credential of that name has another subject, and makes at most one change per run.

### Move to the PerfectThymeTech organization

The repository moved from `marvinbuss/allegro` to `PerfectThymeTech/allegro`. The repository ID (1430241032) is
unchanged; the owner ID is now 98260977. The owner of the deployment identity runs these steps once for `int`,
before the next deployment. The identity is the user-assigned managed identity whose client ID is
`environment.client_id` in `int.tfvars.json`.

1. Preview the new credential:

   ```powershell
   pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -IdentityName <identity> -ResourceGroup <identity resource group> -Subscription <subscription> -Repository PerfectThymeTech/allegro -OwnerId 98260977 -RepositoryId 1430241032 -Environment int
   ```

   Expect `Would create PerfectThymeTech-allegro-environment-int`.
2. Run the same command with `-Apply`:

   ```powershell
   pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -IdentityName <identity> -ResourceGroup <identity resource group> -Subscription <subscription> -Repository PerfectThymeTech/allegro -OwnerId 98260977 -RepositoryId 1430241032 -Environment int -Apply
   ```

3. Start a `terraform-deploy` plan for `int` and check that it signs in to Azure (re-enable public access of the
   state account right before, see [Terraform state](terraform-state.md)).
4. Then remove the credential of the former owner. Preview first without `-Apply`:

   ```powershell
   pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -IdentityName <identity> -ResourceGroup <identity resource group> -Subscription <subscription> -Repository marvinbuss/allegro -OwnerId 34542414 -RepositoryId 1430241032 -Environment int -Remove -Apply
   ```

## Offline verification and cost

```powershell
uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
```

formats, validates and tests every root and module with mocked providers and scans the configuration with the
pinned Trivy image. The CI workflow runs the same command. The environment is serverless where possible: one
replica per app, a serverless data store and a pay-as-you-go workspace, so an idle environment costs little.
Review the plan's change list before approving anything that creates a paid resource.
