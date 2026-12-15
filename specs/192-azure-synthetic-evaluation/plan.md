# Implementation Plan: Protected synthetic evaluations on Azure

**Branch**: `copilot/fix-98260977-1430241032-dc5e2984-7312-4048-9aa2-5e786ddd2b75` | **Date**: 2026-12-15 | **Spec**: [#192](spec.md)

Proposal for analysis. Not implementation approval, platform evidence or permission to deploy.

## Summary

Build a reviewed image on hosted runners, promote its verified digest
through existing Terraform delivery, then run only the promoted template in
Azure. No private runner, public inference, application data or automatic
model switch. #192 owns the evaluation allocation; #119 T046 consumes its
outputs. Smoke never clears T033.

## Technical Context

- **Platform:** existing `int` only, Sweden Central, standard `ubuntu-24.04`
  runners. Terraform 1.17.2, AzureRM 5.15.0, AzAPI 2.14.0 and TLS 4.4.2;
  preserve providers, lock, remote AzureRM state and reviewed `tfplans` blobs.
- **Tools:** Python 3.14 in `code/tools`, pytest, mocked Terraform tests and
  existing CI scans. Package only a small standard-library Python worker and
  synthetic fixture on a pinned non-root base. No web app or database.
- **Bounds:** one job execution across revisions, one completion, one replica,
  1,800 seconds, zero automatic retries and at most 500 model calls. Fixed
  request and token budgets from [sizing](data-model.md#capacity-and-cost).
  No app quota borrowing. No records in application stores.

## Constitution Check

| Principles | Before research → design check |
| --- | --- |
| I, II, XV | Azure and managed identity for live work. Reviewed synthetic source, digest, private service calls, no app permissions. Raw start authority requires a decision below. |
| III–VII, XVII | Document interfaces, ownership, diagrams, recovery and alerts. Bounded Python job, no UI, real-time call path or agent tools. Regional structured telemetry only. |
| VIII, IX | Existing root, pinned providers, protected saved-plan apply. Test first with doubles; separately authorized hosted and live qualification before claiming success. |
| X, XI, XIII, XIV, XVI | One feature directory. Dedicated workflow delivery required; no changes to shared assets here or to #119 artifacts. Independent reviews, fresh post-analysis approval and human merge. |
| XVIII | Smoke validates plumbing only. Preserve #119 FR-033/SC-014, privacy and release gates. |

No exception requested. Missing provider evidence blocks provisioning even
after implementation approval.

Rejected alternatives: a private runner conflicts with FR-001, a second
runtime module adds unrelated deployments and grants, direct start permits
overrides, and workspace-wide result reads expose unrelated logs. See
[research](research.md) for the supporting evidence.

## Project Structure

### Documentation (this feature)

[Research and alternatives](research.md) · [records and sizing](data-model.md)
· [delivery and execution contract](contracts/evaluation.md) ·
[validation and handoff](quickstart.md). Tasks follow design.

### Source Code (repository root)

1. **Preflight.** `code/tools/scripts/synthetic_evidence.py` validates the
   optional `app_environment.synthetic_evaluation` object in
   `code/infra/environments/int/int.tfvars.json`. Use `validate_environment.py`
   for structural checks and `terraform_delivery.py` for both time-sensitive
   authorizations, owner proof, fingerprint, scope of changes and retirement.
   Mirror static invariants in root `variables.tf` and blocking preconditions,
   not advisory Terraform checks. Default off; no placeholder evidence.
2. **Allocation.** Add `synthetic_evaluation.tf` in
   `code/infra/terraform/app_environment/`. Create one AIServices account,
   one `GlobalStandard` `gpt-6-luna` `2026-09-22` deployment with
   `NoAutoUpgrade`, and one `TextAnalytics` account. Require unique custom
   subdomains, local auth and public access off, default deny. Use existing
   `private-endpoint` module twice (`account` group; model `openai`, `cognitive`,
   `ai_services`, Language `cognitive`). Reuse `workload-identity`; grant only
   verified inference and Language data actions scoped to their accounts.
   Expose the [outputs](contracts/evaluation.md#plan-apply-and-outputs)
   in `outputs.tf`. Do not repurpose `model_access.tf` or existing app roles.
3. **Compute.** `synthetic_job.tf`: manual `Microsoft.App/jobs` on the
   existing VNet-integrated Consumption environment. Pin the digest, reviewed
   command, non-secret release metadata, provider hostnames and expected
   endpoint IPs. No ingress, secrets, init containers or application mounts.
   Configure replica timeout 1,800, retry limit 0, parallelism and completion
   count 1. These settings alone do not serialize independent starts.
4. **Start authority (decision required).** `synthetic_control.tf` proposes
   one Terraform-managed Logic Apps Consumption workflow with an ARM-only
   manual trigger, fixed target and managed identity, plus the separate
   federated identity. [Direct start grants template override](research.md#4-authorize-only-a-fixed-start).
   Verify no alternate invocation, queue replay or broader scope; deny
   activation absent proof. Resolve FR-014 versus FR-016 before building.
5. **Protected control.** Main-only `code/tools/scripts/synthetic_control.py`
   verifies review/provenance and handles bounded ARM control per the
   [contract](contracts/evaluation.md). A **dedicated shared-assets PR**
   must supply the manual GitHub caller under `.github/workflows/`, pinned
   actions, permissions, concurrency and required CI checks. Deliver it
   disabled until trusted helpers and approved binding exist. Do not extend
   PR checks with Azure access. Verify the merged caller against the contract;
   a local harness alone cannot satisfy FR-014.
6. **Worker.** `code/tools/synthetic_evaluation/` owns Dockerfile, entry
   point, supervisor and versioned English control. Validate TLS and private
   DNS targets, use managed identity, stateless inference with storage off,
   logging opt-out for Language and strict time, size and request caps. One
   known synthetic case exercises one inference, detection and PII call each.
   Require a nonempty constrained model response, English detection and the
   expected planted synthetic PII finding; malformed or unexpected results fail.
   No echo, generated actions or payload logging.
7. **Operations.** Correlate fixed structured events by execution in the
   regional workspace (UTC, severity, service, environment, event, outcome,
   correlation/trace when available). Use the existing action group for
   job-filtered alerts on any failure, dependency denial, throttling, missing
   completion after 30 minutes or duration over 25 minutes. Platform owner
   stops admission, reconciles executions and follows the new
   `docs/runbooks/synthetic-evaluation.md`. Check schema, retention, redaction
   and alert delivery on synthetic data. Tests live in `code/tools/tests/`
   and the root's `tests/`; update `docs/testing.md` with required checks.
