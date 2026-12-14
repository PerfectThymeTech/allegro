# Implementation plan: Evaluation foundation

**Branch**: `copilot/feature-console-v2-evaluation-foundation` | **Date**: 2026-12-14 | **Spec**: [#119](spec.md)

**Approval blocked (C1).** The sole design target is GPT-6.2 on regional
Standard in Sweden Central with independent English Azure AI Language PII.
No deployment ID, version or usable capacity is assumed. Require the dated
[platform-owner evidence and sizing](research.md#one-regional-transformation-no-conversation)
before approval. No model substitution or non-regional fallback.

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
| Data | Evaluation-only Cosmos containers, regional StorageV2 block blobs and a regional Standard text deployment with Azure AI Language. Private access, TLS, encryption at rest and user-assigned managed identity. |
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
    L -->|Case text only| G[Regional model]
    G -->|Untrusted fields| L
    L -->|Independent verification| P[Regional Language PII]
```

## Storage and processing

1. Authenticate, enforce the [contract](contracts/evaluation.md) and validate
   origin and classification before accepting content. Allocate draft case
   IDs conditionally before upload. At publication require complete cases,
   approved scenario codes and validated agent/community IDs, including
   drafts promoted to real. The [data model](data-model.md) defines the
   visibility boundary, reference lifetime and retry behavior.
2. A committed save makes new/changed real samples eligible for processing
   immediately. Poll committed manifests on restart and on a timer, with a
   conditional lease per sample. On a raise include retained history. Check the
   environment and deadline again before reading and before writing. Never
   process private drafts. No dependence on an in-memory callback succeeding.
3. Submit name, expected result and turns as data in one stateless request
   with a versioned, fixed instruction, no tools, no agent, no history. Parse
   bounded output for exactly three known destinations. Validate each separately
   for encoding, size, English, PII entities and deterministic patterns covering
   every FR-031 category, including contextual customer/contract IDs. Store only
   passing fields. Audit a terminal outcome for each field even on outage,
   invalid envelope, timeout or unsupported language. Never store raw responses.
4. At first storage + 89 days, report expiry and start verified deletion.
   Schedule a separate evaluation-owned Azure Container Apps Job in Terraform
   to reconcile due records and purge independently of API uptime. Use the
   same idempotent deletion logic and durable audit keys under a purge-only
   identity with no inference access. Page immediately on failure, verify
   absence by day 90 regardless of active runs, model or API health. Blob
   lifecycle is a backstop, not a timing guarantee.

## Deployment and operations

- **Prerequisite before T033 (separate PR, not provisioned here):** require
  an isolated protected VNet runner and synthetic model environment independent
  of T046. Record the merged PR reference and verify that only the exact
  reviewed revision may run, with no production access. A new revision
  requires new review. Missing infrastructure or evidence blocks T033.

- Extend `code/infra/terraform/app_environment` and environment validation
  using the existing locked providers, remote backend and modules. Add an
  evaluation identity, internal app, DNS and private endpoints for Blob,
  model and Language, metrics and alerts. Scope data-plane roles to evaluation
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
  production on reviewed Terraform plan, access and recovery drills, regional
  and provider evidence, and jurisdictional collection/disclosure review.

## Constitution Check

Before research: no exception requested. Check regional processing, immutable
publication, retention, authorization and delivery before approving this design.

| Principles | Post-design evidence and required checks |
| --- | --- |
| I, II, XV | Dedicated regional services, signed human context, scoped identities, hostile input and leakage tests. No agent writes. **Approval blocked** on regional capacity and retention evidence. Scan secrets, locked dependencies and actual images; block unresolved critical/high findings per II. |
| III, IV, V, XVI | Python service and contract, three diagrams here and in linked design files. Reject management co-location (shared permissions and failure domain), embedded cases (size), delegated media (audit bypass) and runtime model reuse (residency). Maintain architecture, security, environment, configuration, contract and runbook docs with implementation. |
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
