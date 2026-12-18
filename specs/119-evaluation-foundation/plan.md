# Implementation plan: Evaluation foundation

**Branch**: `copilot/feature-console-v2-evaluation-foundation` | **Date**: 2026-12-18 | **Spec**: [#119](spec.md)

**Enhanced proposal, not approved.** Evaluation service team; v6 revision
of `3b442bcb` on main `931e6302`. Prior approvals do not transfer.
@marvinbuss coordinates the remaining independent reviews and owns deployment
after main. The topology below describes the later commissioned state,
not the initial empty provision. No live action or activation is authorized.

## Summary

Management calls a private evaluation API. The API publishes immutable versions by
switching a pointer after staging, serves media itself and separates erasable inputs
from preserved history. A restartable maintenance loop in the same service handles
expiry and cleanup only. No UI, call handling, execution
queue, judge invocation, score aggregation or runtime changes. #126 must pin exact
asset versions and agent revision, refuse expired/deleted or unreviewed inputs,
and use only `POST /v1/conversations/text` and `WS /v1/conversations/voice`.

## Technical Context

| Area | Decision |
| --- | --- |
| Application | Python 3.15, FastAPI, Pydantic, async HTTPX and Azure Identity, Cosmos and Blob SDKs, JWT verification, OpenTelemetry. Separate uv lock, digest-pinned Linux image and tests. |
| Hosting | Internal-only Azure Container App in the environment VNet, minimum one replica for maintenance. Health probes expose no data. |
| Data | Regional private Cosmos containers and StorageV2 block blobs. TLS, encryption at rest and user-assigned managed identities. No inference or Language service dependencies. |
| Limits | 200 callers, 100 datasets, 50 judges, 20 new drafts per owner, 2,000 cases/version, pages ≤100. One maximal audio version is 57.6 GB before sharing. Never fetch a dataset's media as a unit. |
| Backpressure | Bound concurrent uploads by memory, finite timeouts and two transient retries with jitter for idempotent dependencies. Honor throttles. Reserve capacity for purge and audit. |
| Verification | pytest unit, contract, integration and end-to-end tests, Ruff, mypy, existing CI scripts, Terraform native checks and Pester. [Validation guide](quickstart.md). |

```mermaid
flowchart LR
    U[Human] -->|Entra sign-in| M[Management server]
    M -->|Signed request over HTTPS| E
    subgraph Evaluation
        E[Evaluation API] -->|Conditional commits| C[(Cosmos records)]
        E -->|Private media and text| B[(Blob)]
        E -->|Metadata only| A[(Audit)]
        L[Maintenance] --> C
        J[Independent scheduled purge] --> C
        J --> B
        J --> A
        L --> B
        L --> A
    end
    I[Managed identity] --> E
    I --> L
    P[Purge-only identity] --> J
```

## Storage and processing

1. Authenticate, enforce the [contract](contracts/evaluation.md) and validate
   origin and classification before accepting content. Allocate draft case
   IDs conditionally before upload. On draft writes and publication enforce
   independent UTF-8 budgets for case name (256 bytes), expected result
   (4,096 bytes) and turns or transcript (64 KiB). Reject the entire write
   on overflow without echo or truncation. At publication require complete cases,
   approved scenario codes and validated agent/community IDs. The
   [data model](data-model.md) defines visibility and reference lifetimes.
2. Enforce an absolute ban on real material in the API, storage operations
   and management client, including draft and copy paths, prior versions,
   ratings and replayed requests. Recorded calls are real even if mislabelled.
   Require trustworthy non-personal provenance for derived inputs or refuse.
   No role bypass; exclude restricted records before pagination or counts.
   Authorize deletion and discard from identifiers without content access.
3. At first storage + 89 days mark restricted records expired, retain only
   structured FR-017 metadata internally and start verified deletion.
   Schedule a separate evaluation-owned Azure Container Apps Job in Terraform
   to reconcile due records and purge independently of API uptime. Use the
   same idempotent deletion logic and durable audit keys under a purge-only
   identity with no inference access. Page immediately on failure, verify
   absence by day 90 regardless of active runs or API health. Blob
   lifecycle is a backstop, not a timing guarantee.

## Provisioning boundary

**Smallest change (FR-034).** Keep the existing `app_environment.evaluation`
object in `code/infra/environments/int/int.tfvars.json`. It is the explicit
opt-in, not a new default in shared Terraform or a stage-name condition.
No second enable switch. No other environment supplies this block by
default. No merge trigger or change to the deployment workflow.

| Configuration | Proposed effect on a later, separately approved apply |
| --- | --- |
| Object omitted or null | No foundation resources, definitions, grants, secrets or output delta. Preserve the five base Cosmos containers, TTLs, keys, address stability and existing role maps. Invalid or incomplete input fails validation, not a fallback. |
| `int` as checked in: object present, no digest, `bind_management=false` | **Routine candidate:** one new private regional storage account, Blob service, one empty private container, one private endpoint with a zone group using the existing Blob DNS zone and three empty Cosmos containers. Append only the endpoint to the environment manifest. No data, lifecycle rule, role definition, grant, credential, compute, alert or client change. |
| Separately reviewed controls and pinned digest, management unbound | **Not routine:** Option A cleanup metadata and restricted-object segregation, restricted lifecycle deletion, signing key and vault secret, separate managed identities, minimum role definitions and assignments, internal API, five-minute purge job, six query alerts and storage capacity alerts. No automatic human grants. The digest identifies the image; it is not permission. Keep intake closed until independent erasure, availability and alerting are verified. |
| Later explicit management binding | Only after separate approval, add endpoint, key ID and vault reference with a matching reviewed fingerprint. Never change the public runtime or enable real inputs. |

The first row is the reusable default (XIII). The second is the only
checked-in selection. In `data_store.tf` pass storage presence to the
shared module, default false. Gate `evaluation-control`, `evaluation-records`
and `evaluation-audit` on it; include the separate cleanup container only
with approved Option A. Create evaluation SQL role definitions only for
required workload roles, not simply because a store exists. Keep existing
private network, backup exclusions and shared-key prohibitions. The
existing module creates the deletion rule unconditionally, so **the current
plan is not routine**. Separate the lifecycle resource from empty storage:
default it off in the module, select it only with the reviewed workload
stage and scope it to Option A's restricted container. Keep the positive
retention tests. Never remove a rule protecting existing objects, disable
recovery on an existing store or bypass a scheduled purge to fit this path.

### Routine eligibility and exit conditions

Classify the **whole proposed effect**, not the environment name. T062
can use VIII/X without a domain sign-off for private infrastructure alone
only when all these checks hold:

- Designated non-production `int`, isolated encrypted locked state and
  reviewed base; synthetic or verified non-personal scope only. No data
  admission at this step. Preserve the five existing Cosmos containers,
  original TTLs, identities, roles, management fingerprint and runtime.
- Allow only the seven additive addresses above. Item-level TTL support
  must not set any default expiry or schedule deletion. Confirm effective inherited
  access on the shared account, subnet and zone. No additional audience,
  cross-environment route, role, DNS change outside that endpoint or
  exposure through existing principals. Shared resources are not evidence
  of isolation. If unproven, classify the affected plan as non-routine.
- Record the owner's cost ceiling, currency, duration and cleanup owner
  before a run. Bound storage, endpoint hours, traffic and Cosmos requests
  against it; no traffic or compute workload is planned. No ceiling, a
  material or unknown cost, a replacement, deletion, unexpected effect or
  drift blocks the routine path. No budget or live state is assumed here.
- Rehearse cleanup of **only** the new empty resources, preserving existing
  state and access. Verify emptiness and absence of references or duties
  first. If rollback would destroy data or require a destructive operation,
  retain the resources for separately reviewed recovery. Never auto-destroy.

Isolating this work does not classify the combined PR or an unfiltered
`app_environment` plan as routine. No selective apply, hidden switch or
workflow edit is proposed. The [proof matrix](quickstart.md#provisioning-proof-matrix)
must show the separation; any mixed plan follows the stricter path.

**Inputs.** `int` already supplies `ca-caller-int-evaluation`,
`callerintevaluation`, key ID `int-evaluation-1` and catalogue `synthetic-v1`.
No additional evaluation input for storage alone. See the
[measured baseline](research.md#mock-comparison-2026-12-17).
Verify global name availability, private endpoint subnet capacity and
the bootstrap `blob` DNS zone before provisioning. Preserve existing
protected root inputs, including `management_signin_secret`; no new
storage secret, model settings or guessed image. Workloads later require
a reviewed, published evaluation `sha256:` digest. The current image
workflow builds runtime and management, not evaluation. A directory
assignment is a separate reviewed step requiring the administrator's
explicit user ID, not a storage prerequisite.

The foundation owns **only** the application `evaluation` input and its
conditional fields. Preserve unrelated variable validations, outputs,
identities and DNS, including when a separate #193 change coexists.
Do not require, parse as foundation settings or grant access to its
protected runner, `evaluation_services` or AI resources. Exercise each
side absent and combined with representative unrelated inputs. Preserve
existing runtime and management image workflows; they do not publish an
evaluation image. Under XV, distribution alone (including unbound client
code) requires no additional sign-off. Trusted scans, provenance, integrity,
immutable writes and incident holds still apply. No promotion, release tag
or operational effect follows from publishing source or artifacts.

**Upgrade and rollback.** Prior inventory is reported empty, not inferred
from configuration. Before any transition compare the exact plan against
the last approved state. Block removal or replacement of stores, lifecycle
or access needed for cleanup. Do not unset the object or remove the digest
as a rollback. Unbind the client first, restore compatible API/worker
digests and preserve inventory, deadlines, alerts and retries. Do not admit
data in the storage-only state. Unknown inventory or pending erasure
requires review and continuous cleanup, never automatic teardown.

## Option A: independent cleanup without content authority

**Proposed, not a grant.** The current failure is reproduced by
`test_scheduled_purge_denied_tag_and_replace`. Do not fix it by granting
replacement on `evaluation-records`, adding tag writes to mixed media or
running cleanup under the API identity. Check effective inherited access,
not just explicit denies in test doubles.

1. Keep version bodies, ratings and original ordered membership immutable.
   Put only erasable locator chunks and safe expiry projections in a
   separate `evaluation-cleanup` Cosmos container (`/bucket`), never body
   text, ratings or audit. Bind each chunk to a committed publication and
   member IDs. Use create-only staging then the existing control-partition
   commit; no cross-container transaction assumption. The proposed worker
   can read and conditionally replace cleanup chunks only, not create
   versions or replace/delete bodies or ratings. Revalidate ownership and
   original ETag, reload on conflict. ETags are not access control.
2. Keep durable deletion intents, leases, retries and expiry receipts in
   cleanup-owned state. Do not grant general contributor access to shared
   control records. Preserve atomic publication/outbox and append-only
   audit. Separate API tombstoning and reclamation of eligible bodies from
   the independent restricted purge; identify outstanding work by durable
   reference, not body reads. Retain recovery for whole-asset deletion and
   abandoned staging. Do not run the API's general `Store.recover()` with
   the purge identity. Dispatch only cleanup-owned work there, surface
   outstanding API-only failures and retain their markers until the API
   recovers. All deadline-bound work must finish even with the API down.
   No success while required work is incomplete.
3. Use a separately scoped restricted-object container for the simulated
   restricted inventory, with its own lifecycle filter. No real ingestion.
   No purge tag rights on eligible media. Limit the proposed tag operation
   to setting the restricted marker on verified restricted objects, never
   clearing it. Require independently demonstrated enforcement of target
   and tag constraints, not merely a client check. No content upload,
   overwrite, general read or broader account grant. Verify deletion with
   absence evidence; if an Azure action couples this to wider access,
   preserve denial and return for design review. No implied feasibility.
4. Sweep every five minutes without the API. At day 89 block use and
   verify deletion of all copies, staged and legacy objects by day 90.
   Persist progress, remove stale references conditionally, check inventory
   again, project the same audit event once. On any failed tag, replacement,
   verification or sweep: report failure immediately, no healthy heartbeat,
   retry from durable state. Audit alone cannot establish erasure.
5. No migration runs here. Simulate mixed old/new inventory by publication
   ID, compare counts, references and earliest deadlines under a write
   fence, preserve in-flight intents and replay idempotently. Never copy
   restricted payloads to migrate metadata. If old objects share a scope
   with eligible media or an old worker cannot read both layouts, retain
   the old responsible path and escalate; never expand the new role or
   cut over. Demonstrate compatible rollback before any switch.

The extra container boundaries address the measured T056 failure; an
in-place field update in a shared container cannot isolate authority.
Review costs before approval: private endpoint hours and traffic, storage,
operations and Cosmos requests are not free. For workloads also size
Blob capacity (up to 57.6 GB for one full audio version), endpoint/DNS,
Cosmos reads, writes and retries, log ingestion, alerts and compute
(288 scheduled opportunities/day at five-minute intervals). Review
throughput and outage recovery against the original deadline, not a new
24-hour allowance on retry. Unknown capability or cost blocks commissioning.

## Retained non-personal boundary

T050–T055 addressed the earlier model path. Preserve these controls:

- Remove `allow_real_personal_data`, conditional read/write grants and
  processor injection. Ignore stale enablement for authorization; it must
  never stop cleanup. Keep origin checks, source timestamps and effective
  restrictions across history. An unsupported setting is not an activation path.
- Remove T031 (`deidentification.py`), T028 provider fixtures/tests and the
  enrichment half of T032, including provider configuration, dispatch, leases,
  model-only telemetry and check outcomes. Keep expiry scheduling, deletion
  intents, audit recovery and the independent purge entry point. Never
  consume legacy result text; reclaim it with any staged or orphaned objects.
- Align the unreleased OpenAPI 1.0.0, provider and consumer with the
  [revised contract](contracts/evaluation.md). Drop checked fields and
  statuses, not expiry, non-pinnability or judge model references.
- Retire T049's synthetic qualification stage, fixture copy and dedicated
  smoke/import wiring. Preserve common lock and image safeguards, scanning
  the actual service and purge image, not an inert substitute. Verify the
  complete application works with all AI services absent.

## Deployment and operations after separate review

Under XI, ordinary maintainer approval covers only a qualifying routine
design and tasks after the SDD checks. Record independent decisions on
[consequential risks](gates.md#proposed-review-boundary) before approving
affected work. [#273](https://github.com/PerfectThymeTech/allegro/issues/273)
tracks later deployment and activation, not a waiver.

VIII permits one deliberate authorized maintainer invocation for the
reviewed target, scope and exact revision only if trusted automation
independent of the PR enforces least privilege, effects and cost limits,
binds the verified saved plan to run, commit, inputs and target, applies
only that plan and verifies the result. Record outcome and cleanup.
Drift or failure stops the run; changes require a new invocation. Even
where a future trusted path permits an isolated exact-PR test, untrusted
code must not direct privileged execution or receive delivery credentials.
Never deploy on merge or a PR event, or extend privileges to forks.
The existing [delivery workflow](../../docs/runbooks/terraform-delivery.md)
still requires protected manual main-only plan and apply reviews; no
automated routine cost guard is established. Keep those protections.

For all other effects an environment reviewer other than the author
approves planning, then reviews the exact plan, cost and recovery before
separately approving apply. Verify deployed state,
private connectivity, quotas, alert delivery, deletion and rollback with
approved synthetic fixtures before explicit activation for an environment
and audience. The owner must arrange a reviewed evaluation image supply
path; no existing publication is presumed. None of these actions is an
implementation task or implied by merge.

- Build, verification, merge, application deployment, rollback and operation
  have no dependency on #192, #193, `evaluation_services`, a protected runner,
  AI access, models, Azure AI Language or qualification evidence. See the
  [handoff to #252](research.md#scope-and-downstream-handoff).
- Extend `code/infra/terraform/app_environment` and environment validation
  using the existing locked providers, remote backend and modules. Add an
  application identity, internal app, DNS and private endpoint for Blob,
  metrics and alerts. Scope data-plane roles to evaluation Cosmos and Blob
  containers only; the purge identity gets only required cleanup, verification
  and audit access. No CI data grants, AI roles, storage keys, SAS, anonymous
  access, public endpoints or geo-replication. Do not inherit public `int`
  ingress. Use separate permit signing material via Key Vault and rotate with
  overlapping verification keys.
- Only the reviewed `Initialize-Identity.ps1` directory step assigns human app
  roles. Directory administrator owns preview, least privileges, idempotent
  assignment to a supplied user and rollback; no reader default. Document in
  `docs/runbooks/terraform-delivery.md`. Do not apply or assign during design.
- Send allowlisted UTC timestamp, severity, service, environment, event,
  outcome, correlation and available trace ID to Azure Monitor. Disable request,
  SDK, prompt, response and exception body capture. Use fixed metric dimensions.
  Monitor liveness separately from readiness (policy, store, audit, Blob).
- Evaluation on-call owns alerts and `docs/runbooks/evaluation.md`: page on
  the first purge failure, a missed 5-minute purge heartbeat, any overdue object or
  audit failure; alert on >1% API/dependency failures or p95 metadata latency
  >2 s over 5 min or >80% item/partition/storage quotas. Triage by
  correlation ID, verify cleanup and recheck quotas.
- Roll out the service before management; rehearse pinned reads and deletion
  in isolation. Roll back the client then service image to compatible digests,
  retain stores and keep a compatible retention loop running. Never restore
  expired content or roll back to an activatable image. Require a reviewed
  Terraform plan before apply. Before release, validate private access,
  throughput, outage recovery and verified deletion with synthetic fixtures
  under normal application controls. No release step enables real data.

## Constitution Check

Enhanced overall. Only the bounded empty infrastructure slice can qualify
under VIII/X. No disabled-increment deferral. See [owners and stop rules](gates.md#proposed-review-boundary).

| Principles | Post-design evidence and required checks |
| --- | --- |
| I, II, XV | Regional private Azure stores, signed human context, scoped identities, hostile input and leakage tests. No agent writes. Scan secrets, locked dependencies and actual images; block unresolved critical/high findings per II. |
| III, IV, V, XVI | Python service and contract, three diagrams here and in linked design files. Reject management co-location (shared permissions and failure domain), embedded cases (size), delegated media (audit bypass) and runtime model reuse (shared load and permissions). Maintain architecture, security, environment, configuration, contract and runbook docs with implementation. |
| VI, VII | No telephony, handoffs or call-path changes. Exercise bounded failures, correlation, telemetry exclusion and alerts above. |
| VIII | Pinned Terraform, private state, fmt/validate/security and plan review; preview and test the documented directory-only exception. |
| IX–XIV | Test first, trace requirements, independent reviews and convergence. XII folded into IX. No shared workflow edits. No implementation before renewed human approval. |
| XVII, XVIII | No frontend or AI behavior. Preserve transcripts and error paths. Test Lab remains required for agent changes until #126. #252 owns live qualification. |

## Project Structure

```text
specs/119-evaluation-foundation/     spec, design, contracts, quickstart, tasks and gates
code/evaluation/                     pyproject.toml, uv.lock, Dockerfile
  src/evaluation/                    API, models, policy, application services and adapters
  tests/                             unit, contract, integration, synthetic storage fixtures
code/contracts/                      evaluation.openapi.json 1.0.0 and README
code/management/management_app/      server-side adapter only
code/infra/                          Terraform, environment inputs and identity script
code/tools/scripts/                  project discovery, checks and image verification
docs/                                maintained guides and runbooks
```
