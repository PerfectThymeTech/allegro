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
`expect_no_changes`, and for `bootstrap` and `app_environment` also `destroy`.

## What a run does

```mermaid
flowchart TD
    Start["workflow_dispatch on main"] --> Check["Validate environment files and the variable slice"]
    Check --> Guard["Verify the protected plan environment"]
    Guard --> Login["Azure login with OIDC"]
    Login --> Plan["terraform plan, saved to the tfplans container with a hash and change count"]
    Plan --> Review["Reviewer reads the private plan"]
    Review --> Approve["Required reviewer approves the apply environment"]
    Approve --> Apply["Apply only the saved plan whose hash matches"]
    Apply --> Verify["app_environment: environment check, result in the job summary"]
```

- **Variable slice.** Each root receives only the `environment` object and its own object (the app root also its
  state coordinates), written to a temporary file outside the repository and removed afterwards.
- **Plan.** The plan is stored privately in the `tfplans` container with a manifest that binds it to the commit,
  the run, the inputs and a one-day window. The workflow prints the hash and the number of changes, never the plan.
- **Apply.** The apply job downloads the stored plan, checks the hash, the manifest and the inputs, and applies
  that exact plan. Nothing is re-planned. A deletion in a plan is blocked unless the plan was created with
  `destroy` or the [narrow evaluation retirement](#protected-evaluation-delivery).
  The one replacement exception is the text model deployment
  (`module.model_access.azurerm_cognitive_deployment.text`): a model change renames it, and Azure can only
  replace a deployment to rename it.
- **Failure.** A failed step prints `terraform_delivery_failed` with a fixed `reason` code, for example
  `terraform_destructive_plan_blocked`, and never the tool output.
- **Check.** After an `app_environment` apply the job runs `check_environment.py` against the
  `environment_manifest` output and fails when a check fails.

## Protection

One GitHub environment exists per deployment environment, named exactly like it (`int`). The plan and apply
jobs of every root run in it, so the deployment identity (a user-assigned managed identity) needs one federated
credential with the subject `repo:marvinbuss@34542414/allegro@1430241032:environment:<env>`
(`repo:marvinbuss@34542414/caller-ai@1430241032:environment:<env>` until the repository is renamed, see
[Renaming the repository](#renaming-the-repository)). GitHub puts the owner ID (34542414) and the repository ID
(1430241032) into the subject next to the names. `Set-DeploymentFederation.ps1` adds or
removes it. The environment requires reviewers who are not the author of the
run, so a reviewer approves both the plan job and, after reading the plan, the apply job. The delivery script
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

For `int` also verify the [empty evaluation storage boundary](evaluation.md).
No new rights, data, deletion or workload changes are part of that selection.
Stop on any unexpected effect or missing isolation and cost evidence.

`expect_no_changes: true` fails the plan when it contains any change. Run it after an apply to prove that a second
run changes nothing, and periodically to find drift.

## Teardown

`destroy: true` plans the removal of `app_environment` or `bootstrap` and still needs the protected apply. It is
refused for `state`. Remove `app_environment` before `bootstrap`.

## Protected evaluation delivery

Keep the [optional inputs](../environments.md) absent until separately authorized.
The existing hosted application workflow is the only delivery path. It refuses
evaluation changes without the trusted publication verifier, protected approvals
and a healthy existing foundation. No controller, promotion or live behavior
is verified by the offline tests.

1. Verify the [tenant prerequisite](#synthetic-control-api-prerequisite). Use
   `int` with required individual platform-owner reviewers, self-review and
   admin bypass disabled. Missing protection metadata blocks delivery. Review
   both image bindings, the controller's code, permissions and exposure, and
   the dated evidence and recalculated sizing on main. The calculation date must
   be on or after every evidence, workload source and price observation, even
   with a recomputed fingerprint. Both plan and apply check this. The controller reviewer
   must be independent of its author. The shared publication verifier must
   authenticate this review and both promotions; input fields cannot certify them.
   The separate controller promotion needs an `int` environment review
   `synthetic-control <source_sha> <digest> <configuration_sha256> permissions exposure`.
   Re-promote with fresh independent approval for each changed configuration
   even if the controller source and digest stay fixed. Retain the run references:
   exactly one successful promotion must match that tuple across complete results.
   Other configurations do not qualify. Duplicate matches, unavailable history
   or more than 1,000 filtered runs block delivery; never choose the newest by default.
   The trusted main publishers must finish a hosted `verified-<hash>` job only
   after archive, scan and anonymous digest checks. For the controller the hash
   is the digest without `sha256:`; for the evaluator it is SHA-256 of the
   sorted, compact release JSON. Missing jobs, expired artifacts or unavailable
   authenticated metadata block delivery. The workflow wiring is separate.
   Plan and apply use the profile in the independently verified release binding,
   never a dispatch option or candidate label. Smoke must match the exact
   trusted fixture hash, one case, three checks and one call to each provider
   operation. Allow at
   least 206 input and 64 output tokens, 270 context and per-call tokens,
   one 62-character document and 198 request bytes. Review changes to these
   bounds together with the fixture and serialization. The `suite` profile
   binds a separately reviewed fixture hash, case/check totals and per-operation
   call totals to its own release. The model total must match the reviewed
   schedule (maximum 500), and detection and PII totals must fit the CI sizing.
   The smoke fixture cannot be promoted as a suite. Unknown profiles or
   mismatched provenance, sizing or signed receipts fail closed.
   Both builds use `code/` as context with Dockerfile-specific allowlists.
   Pass only a credential-free package index via BuildKit's `package_index`
   mount for hash-checked installs, never an authenticated URL or access token.
   Do not embed private feed settings in source, build arguments or images.
2. Obtain the configuration SHA-256 with the existing `--operation check` on the
   exact checkout, root, environment and plan container. On the first attempt
   only, approve the protected plan job with the environment review comment
   `synthetic-plan <configuration_sha256> run-control <main_sha>`. Review the private plan.
   Confirm evidence and sizing at apply with
   `synthetic-apply <configuration_sha256> run-control <main_sha> <plan_sha256>`.
   Name the full protected main SHA of this delivery, not the earlier publisher.
   Retirement omits `run-control <main_sha>` because it promotes no dispatch.
   These are authenticated **environment reviews**, not PR comments. Restart
   from a fresh dispatch if inputs, evidence or approvals change.
3. Both operations check the current release and freeze the prior controller
   at its state-derived HTTPS origin. Initial creation needs an existing
   application environment and no prior allocation. An occupied, incomplete
   or ambiguous state stops delivery. Reject mixed drift or unrelated changes.
   Recheck the saved plan before apply. Leave admission frozen even on success.
   Neither job unfreezes it. **Activation is blocked in code** pending
   [#250](https://github.com/PerfectThymeTech/allegro/issues/250) (one Start
   bound to one execution under verified permissions) and
   [#251](https://github.com/PerfectThymeTech/allegro/issues/251) (reviewed
   preservation-only saved plans). `unfreeze` stops before consuming approval;
   no input or approval can lift these holds. Reject unrelated application
   changes while enabled. Do not disable evaluation to bypass retirement or
   move a protected resource to another address. After both changes are
   implemented, evidenced and independently reviewed, protected enablement must
   confirm the same applied binding, verified alert routing and reviewed cost
   controls with `synthetic-unfreeze <configuration_sha256> run-control <main_sha> <plan_sha256>`;
   this is not a dispatch option or an instruction to enable now. A separately
   reviewed downstream job in the **same run and first attempt** must call the
   delivery helper's `--operation unfreeze` with the original plan checksum.
   Shared workflow wiring is not present here. After apply, protected delivery
   writes a create-only `applied.json` alongside the private plan, binding its
   manifest and the hash of the resulting Terraform state view. Approval already
   present at that point is invalid. Require exactly one successful `deploy / apply`
   job (including its environment check) at the same SHA, unchanged state and a
   still-valid plan. Recheck the frozen controller, sizing, costs and alerts.
   The create-only `activation.json` consumes the approval before the maintenance
   request. Neither marker proves activation. On uncertain delivery, confirm
   actual admission state, freeze through protected delivery and restart review;
   never delete a marker or retry an ambiguous activation.

   **Dispatch evidence (offline only).** Independently authenticate the current
   protected deployment version and promotion. Bind the SHA-256 of the original
   `environment_manifest` bytes (1 to 65,536 bytes) and the exact run-control
   SHA to the repository, workflow, tenant, `int` subscription, resource group,
   Container Apps environment, controller name, image and API identity, dispatch
   client, release digest and sizing fingerprint. This is not the plan manifest.
   Verify before parsing or choosing the controller origin. Recheck the same
   promotion after review, before requesting tokens. No trusted reader is wired:
   absent, stale or changed proof blocks dispatch. A hash sent alongside a
   replacement manifest cannot authorize it. Do not repair it from caller input.

   **Application-only preservation is offline only (#251).** A frozen,
   idle allocation must match the reviewed inventory, service outputs, state
   lineage and serial, network, DNS, monitoring and effective access including
   inherited grants. The only eligible writes are reviewed immutable image
   digest changes on the existing runtime or management app and corresponding
   manifest entries. A verified no-op issues no apply. Other application
   resources, including any foundation resources, must remain unchanged;
   no consumer grant is eligible. This rule does not require the independent
   #183 foundation to be absent and does not alter ordinary off-mode delivery.
   Root data reads may participate only when their prior and planned values
   match an independently authenticated snapshot. That snapshot always
   carries an authenticated root data map; only an explicit empty map
   proves that there are no reads, and a missing map refuses. Reject
   substitutions or drift at plan and again at apply; do not expose plan
   state or state values in the review artifact.

   The delivery SHA still identifies the checkout, owner review and saved
   plan. It does not replace the deployed `RUN_CONTROL_SHA` on an unchanged
   release and controller image. Before planning, verify the single deployed
   binding against the independently reviewed and freshly observed controller
   environment. Keep that binding through apply and repeat the proof under
   freeze. Reject missing, duplicate, stale or conflicting evidence; never
   retry a failed preservation check as a promotion. Only initial deployment
   or an explicitly reviewed, isolated release or controller image rotation
   can install a new dispatch revision. A later main commit alone cannot.
   During rotation compare the exact controller update and, for a release
   change, the job update. Match the approved images, release (including
   the controller's copy of job settings), matching release-bound sizing
   fingerprint and its Terraform marker, and dispatch revision. Reject
   any other change, including roles, scopes, network settings, secret
   references or outputs, at plan and again on the saved bytes.

   The private version 2 manifest binds `class: preserve` and `boundary_sha256`
   alongside the existing whole-configuration, run, checksum and expiry
   controls. Apply requires fresh independent proof under the same exclusive
   freeze and recomputes the class from the exact saved bytes. This class
   produces no activation receipt. The live proof source is unavailable:
   refuse rather than use plan data, a flag or a mock as owner evidence.
   On missing proof, changed state or uncertain apply, keep admission frozen,
   reconcile state and access with the delivery owner and restart review
   with a new plan. Never retry an uncertain write, turn evaluation off to
   bypass the guard, or mix application changes with rotation or retirement.
4. To retire, retain the controller binding and supply `retire` with the exact
   prior release. Require positive idle confirmation and zero dependent consumers.
   Review only deletion of the exact evaluation inventory from remote state
   and removal of its service output. A changed ID, unknown consumer count,
   new write or replacement blocks retirement. Never use omission, `off`,
   a whole-root destroy or direct state edits to bypass retirement. After
   verified retirement remove both optional inputs.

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
| Add or remove the deployment identity's federated credential (`Set-DeploymentFederation.ps1`) | Before and after a repository rename | Repository owner (Managed Identity Contributor on the deployment identity) | [Renaming the repository](#renaming-the-repository) |
| Copy the int-pinned tags without changing digests. For a mirror, run `ci.py prepare` first, then use `--no-sync`; for CI or the public index, use `--locked`. Check Buildx in the temporary Docker session before running `copy_int_images.py`. | Once, after the first successful public publication under `ghcr.io/perfectthymetech/allegro/*` and before the next int deploy | Maintainer with read access to the sources and both destinations for preview. Only `--apply` also requires write access to both destination packages. | [One-time copy of the int tags](image-publishing.md#one-time-copy-of-the-int-tags) |

## Synthetic control API prerequisite

Evaluation is off by default. Do not enable the existing environment's public access
to accommodate it. The checked-in `int` foundation already permits external ingress.
Both the proposed configuration and the prior deployed state must support it;
on a private foundation, refuse evaluation rather than opening the environment
or relaxing application ingress rules. Only the control app needs external HTTPS; it must authenticate
every route. The supervisor job has no ingress. Both providers and the regional
admission container are private. Terraform creates the container through ARM, not
the Blob data plane. This storage is **not** the Terraform backend.

Before proposing an enabled plan, the directory administrator checks an **existing**,
dedicated, single-tenant Entra API and enterprise application in the deployment tenant.
Preview with read-only `az ad app show --id <api-client-id>` and
`az ad sp show --id <api-client-id>` in that tenant. Check `AzureADMyOrg`,
`api://<api-client-id>`, v2 access tokens, and an `optionalClaims.accessToken`
entry with `name: idtyp` on the **API** application (not on the callers).
Require no delegated access, credentials or redirect URIs, and no reuse of
runtime or management audiences. Record only the
client ID in `app_environment.synthetic_controller.api_client_id`. If missing,
ambiguous or incorrect, stop. Directory creation/repair requires a separately
reviewed, tested, idempotent administrator script with preview and rollback per
the checklist above. The existing application registration script does not set
up this API. Never grant directory writes to delivery or evaluation.

Verify the immutable GitHub owner and repository IDs, `int-evaluation` main-only
policy, no bypass or self-review, and the exact federated subject. Once the caller
identities exist, verify tokens actually issued for this API to dispatch, job and
maintenance before signing off delivery or activating admission. Each token must
have `idtyp=app`, no `scp`, and the expected tenant, audience and route-specific
principal. Verify that other callers and cross-route requests are rejected. Record
the check outcomes, not the tokens.
Verify effective assignments including inherited ones. Only the controller can
start the job: its role cannot enforce a bodyless Start. Review the actual code,
digest promotion, ingress, rights and cost separately. Language's `analyze-text`
permission covers the operation; enforce English detection and PII only in the job.
If verification fails, keep admission frozen. To roll back, confirm shutdown and
retire through protected delivery before the directory administrator removes
dedicated access or registration via its owning procedure. Never delete shared
identities or remove Terraform-managed bindings in the directory.

The controller reads one private `admission/slot.json` record and updates it
only by ETag under an infinite Blob lease. It never creates or resets a missing record. A separately authorized
first deployment needs a private initialization procedure for the new, unused
container: frozen, fence and exposure zero, empty `charges`, `rate_history` and used markers,
no run, verified consumer count, and alerts unverified. Only deployment may
create the slot with `If-None-Match: *`. On that creation ETag, acquire the
infinite lease (`x-ms-lease-action: acquire`, `x-ms-lease-duration: -1`,
`If-Match` set to the creation ETag). Propose the UUIDv5 URL-namespace ID
of the exact HTTPS slot URL followed by `#` and the quoted ETag. Verify the
returned lease ID and read back the same frozen record and ETag under lease
before any further initialization. A conflict, lost reply or changed record
blocks use; never retry by overwriting the slot or assuming acquisition.
This is modeled offline only, not a controller startup action.
The ID is a continuity check, not a credential. Each read requires
both that lease and the matching ETag. After each conditional write, change the
lease to the new ETag's ID under `If-Match`; this preserves `Last-Modified`.
Use the same protocol for protected initialization updates. A restored copy,
missing lease or interrupted rotation must block admission, including after
restart. Every process start is untrusted. Before it admits, unfreezes,
records a cancellation or touches another process's unfinished run, the
controller needs an independent, deployment-owned observation for a one-use
challenge. That observation must match the deployment, environment,
controller identity, job, slot and release scope. It must also match the
latest generation, the exact ETag and lease, and the digest of the complete
stored record, and still be fresh at the conditional write it authorizes.
Only that injected offline verifier is modeled. The deployed controller has
none until [#250](https://github.com/PerfectThymeTech/allegro/issues/250)
authorizes one, so a deployed or restarted process cannot admit, unfreeze or
clean up. A missing, stale, replayed, expired or mismatched observation
quarantines the slot without repairing it. It raises one signal per stored
version and sends nothing. Proven work is never resumed, and non-launch is
never inferred. A proven recovery may only revoke and stop an
already-verified named execution under its current fence. The process also
remembers its own cancellations, so a rolled-back record can't revive a
cancelled dispatch there. Escalate to the platform owner for reconciliation; never break or
reacquire a lease to force recovery. This assumes the authorized storage owner
does not roll back both the record and lease together. Before activation, verify routing and
bind the review to the hash of the deployed controller's release and sizing
projection. Missing initialization, uncertain history or a changed projection
blocks use. Never recreate a lost record to clear a run. A signed receipt and
timely workflow confirmation decide the outcome, not a Start response or a
clean exit. Even after success, retain the slot until the exact named execution
has corroborating terminal status, end time, expected exits and no pending calls.

Confirmation consumes the projection once. The conditional decision write is
not a pass by itself: read the same Blob version over the private connection
and check `Last-Modified` against the original deadline, reserving two seconds
for HTTP date precision and clock uncertainty. Verify clock alignment and
header availability before enabling. Missing, inconsistent or late timing
evidence fails closed. Cleanup preserves the resolved outcome; never recover
a passing workflow from the slot after losing the final reply.

The regional workspace watches controller events keyed by opaque `execution_ref`.
Emit `admitted`, `completed`, `failure`, `dependency_failure` and `quarantine`;
report numeric `elapsed_seconds`, `cpu_percent`, `memory_percent`, `period_exposure`
(the reviewed currency and rolling period) and `residual_per_hour`, never sample
content. An admission without completion after 30 minutes alerts independently
of the verdict. Before enabling, verify ingestion and the existing action group's
recipient and escalation routing. Alert delays or missing telemetry must never
extend the deadline or release the slot. Cost alerts are not billing caps.

The slot retains timestamped planned charges across releases. Count admissions
strictly newer than `now - period_hours` plus the proposed run. Keep an outstanding
reservation even past that boundary. The planned charge covers the first
`evaluation_seconds` from admission, even on early cancellation. Accrue the
original residual hourly rate from the end of that interval, **not** from the
dispatch deadline. Estimate through now while work is uncertain; settle once
against the corroborated end time, not the later observation time. A projected threshold
hit freezes admission; a declined run incurs no reservation. Escalate to the
reviewed owner and backup, reconcile actual Azure charges, and obtain a fresh
protected unfreeze. Time alone never clears a freeze. A currency change, missing
history or widening the period into discarded history blocks use; do not reset
the slot to work around it.

Keep `rate_history` across runs, restarts and release changes. Model, detection
and PII each use rolling 60-second and one-second windows; per-run counters
are separate. Count a reservation even if unsent, and count a completed or
remotely cancelled request from settlement so delayed sends do not shorten the
window. Never initialize an empty history to recover an existing slot.

## Renaming the repository

The product is called Allegro; the repository moves from `marvinbuss/caller-ai` to `marvinbuss/allegro`. The
workflows and the delivery script are guarded by the repository ID, so they keep working. Since the repository
moved to the `PerfectThymeTech` organization, container images are published under
`ghcr.io/perfectthymetech/allegro/*` ([image publishing](image-publishing.md)); the path no longer depends on the
repository name. Only the federated
credential names the repository. The owner runs the steps in this order:

1. Merge the change that guards by repository ID (feature 008).
2. Add the credential for the new name (preview first without `-Apply`). The deployment identity of `int` is the
   user-assigned managed identity whose client ID is `environment.client_id` in `int.tfvars.json`:

   ```powershell
   pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -IdentityName <identity> -ResourceGroup <identity resource group> -Subscription <subscription> -Repository marvinbuss/allegro -OwnerId 34542414 -RepositoryId 1430241032 -Environment int -Apply
   ```

3. Rename the repository to `allegro` in its GitHub settings. GitHub redirects the old address.
4. Verify:
   - CI runs on `main`;
   - the `images` workflow publishes to `ghcr.io/perfectthymetech/allegro/*`;
   - `terraform-deploy` plans and applies on `int` (re-enable public access of the state account right before,
     see [Terraform state](terraform-state.md));
   - the alert `runbook_url` (`https://github.com/marvinbuss/allegro/blob/main/docs/runbooks/monitoring.md`)
     opens.
5. Remove the credential of the old name:

   ```powershell
   pwsh code/infra/scripts/identity/Set-DeploymentFederation.ps1 -IdentityName <identity> -ResourceGroup <identity resource group> -Subscription <subscription> -Repository marvinbuss/caller-ai -OwnerId 34542414 -RepositoryId 1430241032 -Environment int -Remove -Apply
   ```

   The script removes only `marvinbuss-caller-ai-environment-int` with the old subject. A credential for the old
   repository that was created by hand under another name is listed on the managed identity's "Federated
   credentials" page; remove it there.
6. Everyone updates their clone: `git remote set-url origin https://github.com/marvinbuss/allegro.git`.

The script previews without `-Apply`, changes nothing when the credential already matches (or is already gone),
stops with exit code 1 when a credential of that name has another subject, and makes at most one change per run.

## Offline verification and cost

```powershell
uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
```

formats, validates and tests every root and module with mocked providers and scans the configuration with the
pinned Trivy image. The CI workflow runs the same command. The environment is serverless where possible: one
replica per app, a serverless data store and a pay-as-you-go workspace, so an idle environment costs little.
Review the plan's change list before approving anything that creates a paid resource.
