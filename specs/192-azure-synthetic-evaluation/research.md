# Protected evaluation: decision record

Design research, 2026-12-15. No tenant, registry, deployment or live service was
tested. This is **not** platform-owner evidence. See [the contract](contracts/evaluation.md)
for the checks that precede any resource creation.

## 1. Reuse the deployed `int` foundation, not the runtime deployment

**Decision.** Add an optional service file to the existing
[root](../../code/infra/terraform/app_environment/main.tf). Use its application
group, bootstrap state, private endpoint subnet, DNS zones, Container Apps
environment, regional workspace and action group. The
[endpoint module](../../code/infra/terraform/modules/private-endpoint/outputs.tf)
also exposes the expected private address for probes. Use the
[model pattern](../../code/infra/terraform/modules/model-access/main.tf), not a
second invocation of that module: it mandates a live deployment and runtime
role. A separate root would duplicate state, identity and delivery machinery.
No change to the shared NSG, public app setting, app secrets or runtime quotas.
The [network](../../code/infra/terraform/modules/network/main.tf) does **not**
provide outbound isolation. Private endpoints protect service ingress; separate
identities, no store grants and reviewed code are essential.

**Evidence boundary.** [#119 at 177b4eed](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/specs/119-evaluation-foundation/research.md#evidence-by-decision-point)
distinguishes availability from usable [quota](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/quota),
[Language limits](https://learn.microsoft.com/en-us/azure/ai-services/language-service/concepts/data-limits)
and [provider handling](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy).
Only inference can be global. Neither private routing nor stateless requests
prove retention or monitoring terms. Do not inherit #119's illustrative throughput
or assume a catalogue entry supplies capacity. Recompute both workloads together
from the [sizing inputs](data-model.md#capacity-and-cost); never auto-select Sol.

## 2. Hosted delivery is not ARM-only

**Decision.** Preserve the existing [caller](../../.github/workflows/terraform-app-environment.yml)
and [reusable workflow](../../.github/workflows/terraform-deploy.yml). Keep
`TF_RUNNER_LABELS` unset or at the current hosted default. No runner-side
model, Language, vault or private DNS connectivity is required. Do not infer
live reachability from a mock test. Collect the following proof on the actual
hosted runner only in separately authorized protected operations.

| Dependency | Basis and required verification |
| --- | --- |
| GitHub API, OIDC issuer, Entra | Verify current repository/owner IDs, branch and reviewer protections, latest reviews, workflow identity and token exchange. Derive the subject from the actual repository, not an old owner in a runbook. |
| Azure Blob over TLS | [State and plans](../../docs/runbooks/terraform-state.md) use authenticated network-reachable Blob, not ARM. Prove backend init, bootstrap read, lock/release, private `tfplans` write/read and exact hash before apply. Never publish bytes, use keys or open additional endpoints. |
| Tooling and images | Verify pinned setup, provider downloads against locks, base pulls, Trivy and its database, immutable Actions artifact transfer, GHCR push, manifest digest and anonymous pull by digest. Require Azure pull separately. |
| Existing app checks | [Delivery](../../code/tools/scripts/terraform_delivery.py) deploys existing secrets via [ARM](../../code/infra/terraform/modules/key-vault-secret/main.tf). Preserve deployment-only secret injection, Graph checks and [conditional functional journey](../../code/tools/scripts/check_environment.py) against configured app origins, including WebSocket access. These are not evaluation probes. Failure blocks qualification; never loosen app access. |

Keep the evidence in the existing variable slice: [environment validation](../../code/tools/scripts/validate_environment.py)
rejects extra files. A Terraform precondition alone cannot repeat a clock check
on a saved plan. Revalidate immediately before apply in the delivery helper.
Its existing one-day manifest lifetime, hash and run binding remain stricter
independent checks. Removing an enabled object is **not** teardown: normal
deletes are blocked. Use an explicit reviewed, delete-only retirement transition.

## 3. Separate preparation, promotion and execution

**Decision.** Follow [image publication](../../.github/workflows/images.yml)
for registry, scanning and anonymous pulls, but not its combined build/push job.
It covers runtime and management and is not a review gate for an unmerged SHA.
Use an unprivileged build and a fresh publisher that never runs the candidate.
Require explicit authorization to publish the synthetic-only image publicly.
Do not publish private source or fixtures; block if the package cannot be
distributed this way. No registry password on the job. Neither a tag, an image
label nor a PR-supplied artifact proves origin.

Promote each verified digest by reviewing the non-sensitive binding in a
**later** main revision and applying the saved plan. This costs one review
cycle per promotion but avoids self-referential SHAs, mutable tags, Terraform
drift and passing a new image at start. The target can still be an unmerged
PR head. The trusted control revision and evaluated source are distinct.

## 4. Authorize only a fixed start

**Decision proposed for analysis.** A manual [Container Apps Job](https://learn.microsoft.com/en-us/azure/container-apps/jobs)
has a private network path and no always-on worker. A hosted evaluation cannot
reach private endpoints and a VNet runner is explicitly excluded. Scheduled or
event starts would remove the per-run approval.

**Important limitation:** [Jobs Start](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/jobs/start?view=rest-resource-manager-containerapps-2026-07-01)
accepts replacement containers, including init containers. A custom role
granting `Microsoft.App/jobs/start/action` cannot distinguish an empty request
from a replacement template. Job-scoped RBAC, post-start inspection, or a
client-side check alone cannot prevent execution of the latter.

Place the raw privilege only behind a single Terraform-defined, no-input
[ARM workflow trigger](https://learn.microsoft.com/en-us/rest/api/logic/workflow-triggers/run?view=rest-logic-2019-05-01)
in Sweden Central. Its managed identity can start only the pinned job. The
federated caller can invoke that trigger, read and stop that job but **cannot**
start it directly. No arbitrary URL, request forwarding, callback access,
workflow editing, run-history access or additional data permissions. Treat
[workflow editors](https://learn.microsoft.com/en-us/azure/logic-apps/set-up-security-permissions)
as privileged infrastructure owners. This changes the literal scope of FR-014;
require a human decision before implementation. Verify ARM-only invocation,
disabled public trigger paths, serialization and correlation before enabling;
if unsupported, stay disabled, never fall back to direct start.

## 5. Keep the result regional

**Decision.** Use the [execution GET](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/job-execution/job-execution?view=rest-resource-manager-containerapps-2026-07-01)
template, timestamps and detailed container completion, not logs or a successful
start response. Azure supplies no application result payload there. The immutable
entry point must validate an explicit complete result *inside* the job before
it can exit successfully. Report aggregate **run** counts (one passed or one
failed), not guessed field counts. A bare `Succeeded` is insufficient. Keep
case-level evidence and telemetry regional. [Console logs](https://learn.microsoft.com/en-us/azure/azure-monitor/reference/tables/containerappconsolelogs)
can cover the entire environment: no workspace reader grant to GitHub.
Reject a shared result store or GitHub write credential in the worker; neither
fits the job identity. #183 must verify its actual full suite, not these smoke
counts, under the same fail-closed result contract.
