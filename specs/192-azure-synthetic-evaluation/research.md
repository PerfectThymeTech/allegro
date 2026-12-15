# Protected evaluation: decision record

Design research, 2026-12-15. No tenant, registry, deployment or live service was
tested. This is **not** platform-owner evidence. See [the contract](contracts/evaluation.md)
for the checks that precede any resource creation.

## Reuse assessment for analysis pass 1

[Maintainer direction](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7731325949):
**proposal only**. Neither the job, Logic Apps controller nor workflow split
in the original [plan](plan.md) is agreed. [Q1–Q3](questions.md) remain open.
Only ownership of the [independent qualification checklist](quickstart.md#live-qualification-checklist)
is settled. No live acceptance or permission to deploy follows from this analysis.

**Fixed for every option:** standard GitHub-hosted runners, protected main
dispatch and `int-evaluation` OIDC approval, existing `app_environment` ARM
delivery in `int`, and a synthetic-only identity with private access from
Azure. Keep the dedicated Sweden Central `GlobalStandard` `gpt-6-luna`
`2026-09-22` deployment with automatic upgrades off and independent English
Language detection and PII. Only inference may process globally. Keep
workload, underlying results and logs regional; no sample content in logs
or reports. FR-004/005 and #119 FR-023 apply **before any provisioning**,
including an isolated app trial. Compute type is a choice; replacing literal
job references in FR-011–014 would need review, not a silent reinterpretation.

### What can run without T046?

**Reuse the evaluation application’s transformation, not its running API.**
An isolated build of the application with a fixed synthetic entry point is
feasible at the code boundary. Running the normal service unchanged is not.
At [#183 `177b4eed`](https://github.com/PerfectThymeTech/allegro/tree/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation):

- [API startup](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation/src/evaluation/api.py#L32-L56)
  constructs a store, verifier and maintenance loop.
  [Enrichment](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation/src/evaluation/maintenance.py#L104-L115)
  returns immediately with real-data processing disabled. Do **not** enable
  it or grant store, signing, audit, Blob, Cosmos or application credentials.
  A cloned service with disposable stores would still need extra infrastructure
  and would not supply a bounded suite invocation.
- T028 already supplies [versioned cases](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation/tests/evaluation/v1.json).
  T031's [Deidentifier and AzureProviders](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation/src/evaluation/deidentification.py#L38-L220)
  accept an in-memory case, clock, token counter, retention bound, deployment
  and credential-backed provider. Use the real prompt, serialization, local
  rules and independent Language checks. Supply verified token accounting,
  managed identity and a bounded provider wrapper. Keep provider lifetime
  checks separate from the run deadline. Fail on unexpected `unverified`
  fields or provider errors even when the call returns normally.
- #183 still needs its live scoring entry point and image target. Package
  the locked [evaluation project](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation/pyproject.toml)
  and reviewed fixtures only, not an alternate implementation in `code/tools`.
  Exercise the same scorer offline and live; ordinary pytest retains its
  socket ban. No API ingress, production inputs, background loops or caller
  data. #192’s separately reviewed smoke remains independently deployable
  without any #183 code; it tests the same launch contract, not suite quality.

### Smallest proposed ordering change

There is a cycle **only if** T033 is made to depend on the whole application
deployment. The [approved dependencies](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/specs/119-evaluation-foundation/tasks.md#L107-L128)
already let T042–T044 start once the service shape is fixed. Keep the
T033 → T046 edge. Change the prerequisite wording and separate packaging
from full deployment, not the live gate. Arrows below are dependencies,
not changes to #183.

```mermaid
flowchart LR
    A["#192 independent substrate and smoke"] --> Q["Owner qualification after merge"]
    B["#183 T028 fixtures + T031 transformation"] --> C["T044 synthetic image target and scans"]
    Q --> H["#183 verifies handoff"]
    H --> S["T033 author suite, review and bind image"]
    C --> S
    S --> L["T033 mandatory private live run"]
    L --> D["T046 full application"]
    E["T042–T045 complete"] --> D
    D --> F["T048 and final revision checks"]
```

| Owner and point | Proposed delta and proof |
| --- | --- |
| #192, before #183 uses it | Keep the existing `int` root, hosted plan/apply and ARM deployment including the dedicated model. Only the synthetic host, service identities, private endpoints/DNS, monitoring and admission/result controls needed for smoke come early. T046 consumes #192 outputs, never duplicates accounts. Resolve Q1–Q3 before replacing proposed T013–T014, T020–T025 or the job-specific contract. |
| #183 maintainer, only after its own review and reapproval | Replace the VNet-runner wording in the plan, dependencies and open question with protected Azure execution. Bring forward only the synthetic target, dependency/image checks and scan slice of T044 after T031; keep the normal service image checks in T044. No need to move T042, application-specific T043 tests, T045 or full T046. If T046 owns the only possible host, extract **only** its synthetic hosting/wiring into the independent prerequisite instead; never depend on T046 to run T033. |
| Platform owner then #183 maintainer | After prerequisite merge and separate authorization complete [qualification](quickstart.md#live-qualification-checklist). Record the merged references and evidence in #183 before unblocking work on T033. This permits neither ticking T033 nor skipping its suite. |
| #183, within T033 | Author `test_release.py` and scorer **before** selecting the target. Freeze and review the resulting head including the test, build and bind it, then run the real suite on that unmerged revision. Keep T033 open until verified; do not silently continue dependent US4/US6 on doubles. |
| #183, after T033 | Keep T046 dependent on T033 and T042–T045. Leave application storage, signing, internal API, purge, app grants and T048 operational checks later. Recheck the exact final head before merge; new commits, including task edits, invalidate prior revision approval. Record final proof outside the tested tree on the PR to avoid changing its SHA again. |

**Offline is preparation only.** Test fixture expansion, scoring and negative
controls, expiry/deletion with a moved clock, malformed/partial responses,
budget and cancellation races, provenance, denied inputs, mocked Terraform
composition and redaction. These cannot show usable quota, actual network
denial, hosted access, execution termination, live privacy or fidelity.
Keep [FR-033](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/specs/119-evaluation-foundation/spec.md#L817-L829)
and [SC-014](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/specs/119-evaluation-foundation/spec.md#L907-L914):
run every reviewed case including injections and maximum inputs; no retained
identifiers, no missing checks or regressions, all designated safe fields,
correct outcomes and faithful summaries. Dropping everything fails. Record
content-free results on #183. No automatic fallback or switch.

**Timing:** post-merge qualification means after the **prerequisite** merges,
not after #183 merges. Retain T033 as mandatory pre-merge proof and the
release gate for the first and each changed prompt/model. A main-only
candidate build or testing only after T046 would change approved sequencing;
deferring past #183 merge would also change pre-merge policy. Neither is
proposed as a default. Both require explicit maintainer review and reopened
#183 gates; release without live proof is never an option.

### Can a synthetic Container App replace a job?

The [app start operation](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/container-apps/start?view=rest-resource-manager-containerapps-2026-07-01)
has no replacement template parameter, unlike Jobs Start. But it returns
app state or an acknowledgement, **not** a one-shot execution or result.
[Apps restart](https://learn.microsoft.com/en-us/azure/container-apps/jobs#compare-container-apps-and-jobs)
and [replica limits are per revision](https://learn.microsoft.com/en-us/azure/container-apps/scale-app#scale-definition).
Starting work on container boot could run on deployment, restart or scale-out.
An internal HTTP route alone is unreachable from the hosted runner; ARM
does not proxy it. A bare app start therefore fails FR-016/019/020.

Before selecting compute, require proof of these properties for **both**
smoke and suite:

1. **Only approved work.** Use the [trusted handoff](contracts/evaluation.md#dispatch-and-publication)
   for the exact reviewed head, separate unprivileged build and trusted
   publisher. Bind the verified digest, fixture, fixed entry point, deployment
   version and evidence to the protected run approval. Recheck the current
   head, effective review and deployed template immediately before admission.
   A changed tuple requires fresh review and promotion. No candidate scripts
   in privileged jobs, PR Azure rights, direct template writes, arbitrary
   command, environment or input. A boot without authorization does no work.
2. **One attempt.** An app needs a durable, atomic, single-use admission
   record across revisions, not a process lock. In a regional synthetic-only
   control boundary, bind the approval to a unique request, fixed tuple and
   absolute expiry. Atomically claim the single slot before any provider
   request. Reject concurrent, replayed, queued or stale requests. Never
   resume on restart or automatically retry a run, provider call or ambiguous
   start. Reserve each model call before transmission; allow 500, fail before
   sending 501. Include SDK retries in the prohibition. Fence old workers and
   block new starts until termination is confirmed, even after lease expiry.
3. **Request to finish.** Anchor the deadline at the original protected start
   request, not replica readiness or claim. Azure must enforce `start + 1,800 s`
   without GitHub. Include queueing, image pull, startup, calls, result and
   shutdown. Reject late admission; cap each call by remaining time minus
   a verified shutdown margin. Use a local monotonic cut-off plus independent
   Azure expiry and termination covering hung or not-yet-started processes.
   Prove it with delayed startup, runner loss, cancellation and hung-worker
   trials. Merely failing the report, expiring a lease or requesting stop at
   minute 30 is not termination proof. If no enforceable bound, **do not run**.
4. **Proof and cancellation.** A trusted regional verifier must correlate
   one complete result to that request and tuple and require confirmed timely
   completion. Expose only the FR-021 summary via protected observation.
   Cancel invalidates the request, stops work and cannot be reversed by late
   success. Unknown state, disconnect, missing result or mismatch cannot pass.
   No workspace or application data access. A new control store, broader
   identity scope or non-ARM control channel would require explicit design
   review under FR-011/012/014, not an implicit addition.

**Minimum alternative if the app lacks those semantics:** keep the same
reviewed application image/entry point and change only its execution host
to a bounded one-shot primitive. Require native non-overridable admission,
correlated completion and whole-run expiry, or a narrowly scoped Azure
enforcement boundary for the missing functions. A manual job gives execution
IDs but [permits overrides](#4-authorize-only-a-fixed-start) and its replica
timeout alone is insufficient. Neither a raw job nor the earlier controller
proposal is proven or selected. An app also needs a proven ARM path for the
one-use authorization and result; if unavailable, it is not a drop-in host.

### Are shared workflow edits unavoidable?

**Not for deployment or offline testing.** The existing
[application caller](../../.github/workflows/terraform-app-environment.yml)
and [delivery workflow](../../.github/workflows/terraform-deploy.yml#L40-L55)
can deploy reviewed main configuration by ARM; validators and ordinary
tests can run through existing scripts. Keep `int` apply separate from run
approval. Applying a digest must never itself start evaluation.

**For the current in-repository execution contract, yes, unless a conforming
trusted caller already exists elsewhere.** [Images](../../.github/workflows/images.yml#L17-L32)
builds runtime/management in the publishing job, not an independently
reviewed unmerged evaluation SHA. Terraform has deployment credentials,
no target-SHA dispatch or separate `int-evaluation` job. [Release review](../../.github/workflows/release.yml)
is a read-only preflight. A script cannot narrow the enclosing job's token
or add a reviewer environment. Existing PR CI must remain unprivileged.

First verify any maintainer-supplied caller against the same repository,
trusted main, hosted runners, explicit dispatch, exact review, separate
build/publish, protected OIDC and ARM run/observe requirements. Otherwise
the smallest in-repository change is a thin trusted workflow entry with
separate permission contexts delegating to reviewed helpers; extending a
workflow versus adding one is a choice. Principle XIII requires a dedicated
PR **if** `.github/` changes, not a new workflow issue by default. Moving
execution into Terraform apply, using a workstation or postponing until
merge is not equivalent. T025's assumed dependency remains under review.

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
