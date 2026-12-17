# Implementation plan: Evaluation foundation

**Branch**: `copilot/feature-console-v2-evaluation-foundation` | **Date**: 2026-12-17 | **Spec**: [#119](spec.md)

**Enhanced proposal, not approved.** Increment owner: evaluation service team.
Baseline `260bc5e7`, previously approved design `4136d3a7`; no permission,
design change or deferral is inherited. The user (@marvinbuss) owns deployment
after main and arranging independent reviews in [#273](https://github.com/PerfectThymeTech/allegro/issues/273).
Nothing here authorizes publication, live planning, provisioning, deployment,
qualification or activation. The following service topology is the
commissioned-state target for offline simulation, **not** the merge default.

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

## Inactive delivery boundary

**No implicit commissioning (FR-034).** Remove `app_environment.evaluation`
from `int` and leave it absent in every tracked environment. Keep optional
inputs and fixture validation, but no deployable root selects an enabled
foundation in this increment. Bind a root-local commissioning decision to
false, not a variable, environment name, digest, key or management binding.
Use the same effective value for every resource, derived input and output.
Exercise the commissioned topology only through isolated mock-provider
tests of the underlying modules with overridden dependency outputs.
Keep the production root's negative tests separate; do not create a
test switch exposed to a real root. A later reviewed change under #273 is
required to connect the topology. A flag without the negative comparisons
in the [proof matrix](quickstart.md#inactive-increment-proof-matrix) is insufficient.

| Boundary | Never-enabled result, including upgrades from main |
| --- | --- |
| `app_environment` and `evaluation-storage` | No storage account, Blob service, container, policy, private endpoint, DNS association or extra subnet use. Do not evaluate missing settings or access future-only dependencies. |
| `data_store.tf` and `modules/data-store` | Pass a default-false module input. Preserve the five base container keys, TTLs, role maps, addresses and scopes. Add no evaluation containers (including manifests), SQL role definitions, assignments or other changes to the shared account. |
| Identities and secrets | No API/purge identities, storage role definitions/assignments, signing key, Key Vault secret or key rotation. Existing directory phases unchanged; disabled evaluation phase must refuse before CLI access or directory mutation. Exercise reviewed role logic with fake inputs only. |
| Compute, client and operations | No API, scheduled job, metrics or query alerts, probes, client settings, secret references, outbound requests or changes to the environment manifest, reviewed fingerprint, access or application behavior. No evaluation publication or automatic deployment on merge. |

The foundation owns **only** the application `evaluation` input and its
conditional fields. Preserve unrelated variable validations, outputs,
identities and DNS, including when a separate #193 change coexists.
Do not require, parse as foundation settings or grant access to its
protected runner, `evaluation_services` or AI resources. Exercise each
side absent and combined with representative unrelated inputs. Preserve
existing runtime and management image workflows; they do not publish an
evaluation image. Ensure any shipped management component remains unbound
and cannot activate via stale settings; if an affected publication or
other live effect would occur, **stop before it**, including at merge.

**Transition rule.** Off means *never provisioned*, not an operation to
remove a deployment. Compare against the exact base configuration and
synthetic prior-state fixtures. Reject invalid/partial enablement before
credentials or writes. A prior storage-only or commissioned installation,
unknown inventory, or pending erasure is outside the exception. Reject
destructive or access-changing plans and old-client rollback that would
drop cleanup; preserve the existing deployment unchanged. Never infer an
empty store from missing configuration. Keep original addresses and
protect managed resources from destruction; do not rely on `count = 0`
or `prevent_destroy` alone. Require independent review of state continuity
before any affected transition. For an unused increment revert to the
base with no state movement. For prior duties, roll back the client first,
keep a compatible reviewed worker, storage, grants, monitoring and durable
queue until verified completion. No state removal, restore of expired
content, suspension of deletion or deadline reset.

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
Cost of the inactive topology must be zero incremental live resources,
requests and scheduled executions. For commissioning, platform must size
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

Only after main, [#273](https://github.com/PerfectThymeTech/allegro/issues/273)
tracks independent platform, security and privacy decisions on the exact
resulting revision and separate human authorizations. Resolve findings
before the first affected live operation, including publication or planning.
An environment reviewer other than the author approves planning, then the
exact plan, cost, recovery and apply separately. Verify deployed state,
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

Enhanced (X/XI): irreversible erasure, trust, privacy, grants, cost and
infrastructure. Only the disabled increment is proposed for review deferral.
See [owners and stop rules](gates.md#proposed-review-boundary). Unknown
isolation, existing duties or live effects require review before approval.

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
