# Implementation Plan: Protected synthetic evaluations on Azure

**Branch**: `copilot/fix-98260977-1430241032-dc5e2984-7312-4048-9aa2-5e786ddd2b75` | **Date**: 2026-12-15 | **Spec**: [#192](spec.md)

## Pass 3 evidence hold

**Superseded.** [Revised Q1 and Q2](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7743647847)
replace the [prior hold](https://github.com/PerfectThymeTech/allegro/blob/37181bd/specs/192-azure-synthetic-evaluation/plan.md#pass-3-evidence-hold).
Assess [one path](research.md#revised-pass-3-joint-proof-and-work-cutoff):
protected GitHub workflow → authenticated Azure control app → ARM → isolated
synthetic application in a manual Container Apps Job. The workflow proves
review and promotion; the application proves completed checks. The control
app binds them to one execution and enforces admission across releases.
ARM supplies lifecycle evidence, not the verdict. The Automation relay stays
excluded. Review the new trust boundary, instance proof, work cutoff and
positive shutdown evidence before selecting this design.

This is not risk acceptance, host selection or implementation approval.
The [live qualification checklist](quickstart.md#live-qualification-checklist)
remains mandatory. #183 T033 stays blocked.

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
  existing CI scans. #192 packages independent smoke on a pinned non-root
  base. #183 would package its own locked Python 3.15 transformation and
  reviewed fixtures behind the same synthetic entry contract, not the API.
- **Bounds:** one authorized execution across revisions, one attempt,
  1,800 seconds to stop work and decide, zero automatic retries and at most
  500 model calls. Cleanup may cost more and holds the slot. Fixed
  request and token budgets from [sizing](data-model.md#capacity-and-cost).
  No app quota borrowing. No records in application stores.

## Constitution Check

| Principles | Before research → design check |
| --- | --- |
| I, II, XV | Azure and managed identity for live work. Reviewed synthetic source, digest, private service calls, no app permissions. External control ingress and controller authority require review. |
| III–VII, XVII | Document interfaces, ownership, diagrams, recovery and alerts. Bounded Python evaluation, no UI, real-time call path or agent tools. Regional structured telemetry only. |
| VIII, IX | Existing root, pinned providers, protected saved-plan apply. Test first with doubles; separately authorized hosted and live qualification before claiming success. |
| X, XI, XIII, XIV, XVI | One feature directory. Dedicated workflow delivery required; no changes to shared assets here or to #119 artifacts. Independent reviews, fresh post-analysis approval and human merge. |
| XVIII | Smoke validates plumbing only. Preserve #119 FR-033/SC-014, privacy and release gates. |

No exception requested. Missing provider evidence blocks provisioning even
after implementation approval.

Rejected alternatives: a private runner conflicts with FR-001, a second
runtime module adds unrelated deployments and grants, direct Jobs Start permits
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
3. **Synthetic application (candidate only).** `synthetic_app.tf` would pin
   the manual job template on the existing VNet environment: one replica,
   one completion, zero retries, finite replica timeout, no ingress, mounts,
   secrets or init containers. Pin digest, supervisor, release, provider
   hostnames and private IPs. Boot can authenticate and await a single claim
   but never initiates evaluation. A replica limit is not a lock.
4. **Control boundary (requires review).** `synthetic_control.tf` would
   declare a separate, always-on control app, its identity, roles, federation
   and private regional Blob state with DNS. Platform owner maintains
   `code/tools/synthetic_control/` as a separately tested Python artifact
   built and scanned from trusted main, pinned by digest independently of the
   candidate. Isolate raw ARM launch authority from both caller and candidate.
   Only its authenticated control API needs external HTTPS. Verify the
   tenant API registration as a Principle VIII administrative prerequisite
   with owner, preview and rollback in `docs/runbooks/terraform-delivery.md`;
   no directory provider or Graph writes by run jobs. Follow the
   [contract](contracts/evaluation.md#run-control) for conditional admission,
   named stop, verification and cleanup. A watchdog alone cannot prove the
   cutoff. No activation without proven controls on this path.
5. **Protected control.** Main-only `code/tools/scripts/synthetic_publication.py`
   verifies review and provenance; `synthetic_control.py` would submit,
   observe and cancel through that fixed API, which performs ARM operations.
   Preserve existing `int` Terraform delivery. Only trusted dispatch, isolated
   unmerged build, separate publish/binding and `int-evaluation` control
   are missing. Any `.github/workflows/` wiring needs its own Principle XIII
   review. No new runner, deployment workflow or PR privileges.
6. **Payloads.** `code/tools/synthetic_evaluation/` owns the independent
   smoke Dockerfile, supervisor and versioned English control. Validate TLS and private
   DNS targets, use managed identity, stateless inference with storage off,
   logging opt-out for Language and strict time, size and request caps. One
   known synthetic case exercises one inference, detection and PII call each.
   Require a nonempty constrained model response, English detection and the
   expected planted synthetic PII finding; malformed or unexpected results fail.
   No echo, generated actions or payload logging. For T033 use #183's
   `Deidentifier`, `AzureProviders` and `tests/evaluation/v1.json` through
   its reviewed synthetic target, not a copied prompt or smoke scorer.
   [Propose to #183](research.md#smallest-proposed-ordering-change) only
   T044's synthetic packaging/checks after T031. No application stores or
   maintenance. Keep live T033 before T046 and before #183 merge.
7. **Operations.** Correlate fixed structured events by execution in the
   regional workspace (UTC, severity, service, environment, event, outcome,
   correlation/trace when available). Use the existing action group for
   execution-filtered alerts on any failure, dependency denial, throttling, missing
   completion at 30 minutes, duration over 25 minutes, any uncertain shutdown
   or reviewed cost threshold breach. Platform owner keeps admission and
   rotation closed until positive termination, reconciles spend and follows the new
   `docs/runbooks/synthetic-evaluation.md`. Check schema, retention, redaction
   and alert delivery on synthetic data. Tests live in `code/tools/tests/`
   and the root's `tests/`; update `docs/testing.md` with required checks.
