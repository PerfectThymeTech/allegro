# Implementation plan: Evaluation foundation

**Branch**: `copilot/feature-console-v2-evaluation-foundation` | **Date**: 2026-12-16 | **Spec**: [#119](spec.md)

**Reapproval required.** This is the target design, not a description of
the partially implemented [previous revision](https://github.com/PerfectThymeTech/allegro/tree/c9164011956250c31f67825916481eeb94354298).
No implementation until approval. No publication, provisioning, deployment,
live execution or activation is authorized by this design.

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

## Removing the prior implementation after approval

Write the denial, no-provider and purge regression tests first. Retain the
synthetic/non-personal functionality; do not deploy the old code as-is.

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

## Deployment and operations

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

Before research: no exception requested. Check processing geography, immutable
publication, retention, authorization and delivery before approving this design.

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
