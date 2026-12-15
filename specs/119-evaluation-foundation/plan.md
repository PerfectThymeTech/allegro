# Implementation plan: Evaluation foundation

**Branch**: `copilot/feature-console-v2-evaluation-foundation` | **Date**: 2026-12-14 | **Spec**: [#119](spec.md)

**Deployment blocked (FR-023).** The maintainer confirmed Luna availability
only on 2026-12-14. Validate [provider configuration](research.md#evidence-by-decision-point)
and [joint sizing](research.md#sizing-by-model) at protected plan and apply,
including for synthetic CI. Approval to build and test offline does not
authorize publication, provisioning, activation or live calls.

## Summary

Management calls a private evaluation API. The API publishes immutable versions by
switching a pointer after staging, serves media itself and separates erasable inputs
from preserved history. A restartable maintenance loop in the same service handles
expiry and the one permitted model transformation. No UI, call handling, execution
queue, judge invocation, score aggregation or runtime changes. #126 must pin exact
asset versions and agent revision, refuse expired/deleted or unreviewed inputs,
and use only `POST /v1/conversations/text` and `WS /v1/conversations/voice`.

## Technical Context

| Area | Decision |
| --- | --- |
| Application | Python 3.15, FastAPI, Pydantic, async HTTPX and Azure Identity, Cosmos and Blob SDKs, JWT verification, OpenTelemetry. Separate uv lock, digest-pinned Linux image and tests. |
| Hosting | Internal-only Azure Container App in the environment VNet, minimum one replica for maintenance. Health probes expose no data. |
| Data | Regional Cosmos containers, StorageV2 block blobs and Azure AI Language. Dedicated Global Standard inference; `int` resources in Sweden Central. Private access, TLS, encryption at rest and user-assigned managed identity. |
| Limits | 200 callers, 100 datasets, 50 judges, 20 new drafts per owner, 2,000 cases/version, pages ≤100. One maximal audio version is 57.6 GB before sharing. Never fetch a dataset's media as a unit. |
| Backpressure | Bound concurrent uploads by memory, one in-flight transformation per environment, finite timeouts and two transient retries with jitter for idempotent dependencies. Honor throttles. Save does not await inference. Prioritize deletion over enrichment. |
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
    L -->|Case text only| G[Global Standard inference worldwide]
    G -->|Untrusted fields| L
    L -->|Source and field checks| P[Regional Language detection and PII]
```

## Storage and processing

1. Authenticate, enforce the [contract](contracts/evaluation.md) and validate
   origin and classification before accepting content. Allocate draft case
   IDs conditionally before upload. On draft writes and publication enforce
   independent UTF-8 budgets for case name (256 bytes), expected result
   (4,096 bytes) and turns or transcript (64 KiB). Reject the entire write
   on overflow without echo or truncation. At publication require complete cases,
   approved scenario codes and validated agent/community IDs, including
   drafts promoted to real. The [data model](data-model.md) defines the
   visibility boundary, reference lifetime and retry behavior.
2. A committed save makes new/changed real samples eligible for processing
   immediately. Poll committed manifests on restart and on a timer, with a
   conditional lease per sample. On a raise include retained history. Check the
   environment and deadline again before reading and before writing. Never
   process private drafts. No dependence on an in-memory callback succeeding.
3. Verify English source text, then submit name, expected result and turns
   or transcript as data in one stateless Azure OpenAI v1 request
   with a versioned, fixed instruction, no tools, no agent, no history. Parse
   bounded output for exactly three known destinations. Validate each separately
   for encoding, size, English, PII entities and deterministic patterns covering
   every FR-031 category, including contextual customer/contract IDs. Store only
   passing fields. Audit a terminal outcome for each field even on outage,
   invalid envelope, timeout or unsupported language. Disable inference storage
   and opt out of Language logging. Never store raw responses. Check remaining
   lifetime against verified provider handling before each disclosure; if
   insufficient, send nothing and mark affected fields unverified.
4. At first storage + 89 days, report expiry and start verified deletion.
   Schedule a separate evaluation-owned Azure Container Apps Job in Terraform
   to reconcile due records and purge independently of API uptime. Use the
   same idempotent deletion logic and durable audit keys under a purge-only
   identity with no inference access. Page immediately on failure, verify
   absence by day 90 regardless of active runs, model or API health. Blob
   lifecycle is a backstop, not a timing guarantee.

## Model selection

Pin `gpt-6-luna` version `2026-09-22` independently of runtime, judges and
coding agent. The dates are model versions, not API parameters. Global
Standard may process prompts and outputs outside Sweden and the EU. Neither
this nor private access changes the [storage rules](research.md#global-inference-and-regional-storage).
Only if Luna misses the [representative quality criteria](research.md#quality-comparison)
may a reviewed paired evaluation justify switching to `gpt-6.2-sol` version
`2026-11-17`. Repeat FR-023 validation and sizing for that pin
before even a comparison deployment. Configure one model per workload,
never an automatic fallback or a retry on Sol, including on outage or PII failure.

## Deployment and operations

- **Prepare offline after T031:** bring forward only T044's synthetic image
  target and checks. Package the locked `Deidentifier`, `AzureProviders` and
  reviewed fixtures without the API, stores or maintenance. No work on boot.
  The service image stays in T044. Neither image is a prerequisite for #192's
  independent smoke test.
- **Before T033:** require the merged [#192 infrastructure and helpers in #193](https://github.com/PerfectThymeTech/allegro/pull/193),
  separately reviewed and merged shared workflow wiring (XIII), and successful
  [protected deployment and smoke checks](quickstart.md#protected-verification).
  None is assumed. Use the [protected evaluation contract](https://github.com/PerfectThymeTech/allegro/blob/447c02c/specs/192-azure-synthetic-evaluation/contracts/evaluation.md):
  standard GitHub-hosted jobs on trusted main control an authenticated HTTPS
  controller, which starts a fixed private Azure Container Apps Job via ARM.
  Only the job's dedicated managed identity reaches the private providers for
  CI. Neither GitHub nor synthetic execution gets application or production data.
- **T033:** independently review the exact #183 suite SHA, build without Azure
  credentials, scan and publish separately, and promote its immutable digest
  through protected Terraform. Bind one run to that SHA and digest. Changes
  require fresh review and binding. Require the actual live FR-033/SC-014
  suite to pass before T046 and #183 merge. Repeat for changes affecting
  evaluated behavior; never transfer execution approval to a later revision.
- **T046:** consume #192's non-secret `evaluation_services` via the same
  Terraform root local (account IDs and endpoints, model deployment and
  version). Fail on missing or mismatched services. Do not create a second
  allocation or grant the synthetic identity any application roles.
- Extend `code/infra/terraform/app_environment` and environment validation
  using the existing locked providers, remote backend and modules. Add an
  application identity, internal app, DNS and private endpoint for Blob,
  metrics and alerts. Reuse #192's private model and Language endpoints
  and DNS. Scope the application's data-plane roles to evaluation
  containers, storage container and dedicated inference accounts. No storage
  keys, SAS, anonymous access, public endpoints or geo-replication. Keep
  `allow_real_personal_data=false` by default. Do not inherit public `int`
  ingress. Use separate permit signing material via Key Vault and rotate with
  overlapping verification keys.
- Only the reviewed `Initialize-Identity.ps1` directory step assigns human app
  roles. Directory administrator owns preview, least privileges, idempotent
  assignment to a supplied user and rollback; no reader default. Document in
  `docs/runbooks/terraform-delivery.md`. Do not apply or assign during design.
- Send allowlisted UTC timestamp, severity, service, environment, event,
  outcome, correlation and available trace ID to Azure Monitor. Disable request,
  SDK, prompt, response and exception body capture. Use fixed metric dimensions.
  Monitor liveness separately from readiness (policy, store, audit, Blob);
  inference failure degrades enrichment, not saves or expiry.
- Evaluation on-call owns alerts and `docs/runbooks/evaluation.md`: page on
  the first purge failure, a missed 5-minute purge heartbeat, any overdue object or
  audit failure; alert on >1% API/dependency failures or p95 metadata latency
  >2 s over 5 min, >80% item/partition/storage quotas, or oldest pending model
  work >1 hour. Triage by correlation ID, verify cleanup and recheck quotas.
- Roll out the service before management; rehearse pinned reads and deletion
  in isolation. Roll back the client then service image to compatible digests,
  retain stores and keep a compatible retention loop running. Never restore
  expired content or rely on disabling real access to stop deletion. Block
  real ingestion until outage drills demonstrate verified removal by day 90
  with the primary loop down and no resurrection after recovery. Gate
  real ingestion and production on verified provider handling and jurisdictional
  recording, disclosure and global processing review. Require a reviewed
  Terraform plan before apply, synthetic private access and throughput checks
  before activation, and recorded release evaluation before production.

## Constitution Check

Before research: no exception requested. Check processing geography, immutable
publication, retention, authorization and delivery before approving this design.

| Principles | Post-design evidence and required checks |
| --- | --- |
| I, II, XV | Azure global inference, regional stores and Language, signed human context, scoped identities, hostile input and leakage tests. No agent writes. FR-023 gates deployment of this non-realtime step. Scan secrets, locked dependencies and actual images; block unresolved critical/high findings per II. |
| III, IV, V, XVI | Python service and contract, three diagrams here and in linked design files. Reject management co-location (shared permissions and failure domain), embedded cases (size), delegated media (audit bypass) and runtime model reuse (shared load and permissions). Maintain architecture, security, environment, configuration, contract and runbook docs with implementation. |
| VI, VII | No telephony, handoffs or call-path changes. Exercise bounded failures, correlation, telemetry exclusion and alerts above. |
| VIII | Pinned Terraform, private state, fmt/validate/security and plan review; preview and test the documented directory-only exception. |
| IX–XIV | Test first, map the spec to tasks, independent reviews and convergence. XII folded into IX. Shared workflow prerequisites need a separate PR. Only #119 artifacts here; no implementation before human approval. |
| XVII, XVIII | No frontend; preserve transcript and field paths for downstream accessibility tests. Require versioned live synthetic evaluation and recorded results on each model/prompt change; no regression or missing run. Test Lab still applies to agent changes until #126, not a substitute for this transformation. |

## Project Structure

```text
specs/119-evaluation-foundation/     spec, design, contracts, quickstart, tasks and gates
code/evaluation/                     pyproject.toml, uv.lock, Dockerfile
  src/evaluation/                    API, models, policy, application services and adapters
  tests/                             unit, contract, integration, evaluation fixtures
code/contracts/                      evaluation.openapi.json 1.0.0 and README
code/management/management_app/      server-side adapter only
code/infra/                          Terraform, environment inputs and identity script
code/tools/scripts/                  project discovery, checks and image verification
docs/                                maintained guides and runbooks
```
