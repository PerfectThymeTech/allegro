# Implementation Plan: Protected synthetic evaluations on Azure

**Branch**: `copilot/fix-98260977-1430241032-dc5e2984-7312-4048-9aa2-5e786ddd2b75` | **Revised**: 2026-12-21 | **Spec**: [#192](spec.md)

## Implementation and deployment boundaries

The [post-review decision](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7789665595)
supersedes the old consumer sequence. This is a design for fresh approval,
not permission to implement, deploy or run. The offline corrections below
are required before merge; the platform and delivery holds are additional.

[Pass 5 decisions](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7751694124)
select the protected hosted workflow → authenticated HTTPS controller → ARM
→ private manual Container Apps Job design. They remove the separate proof
process, not the [ordinary deployment checks](quickstart.md#protected-deployment-and-operation).

| Stage | Dependency and outcome |
| --- | --- |
| Build and test | T001–T082 are prior work. Only after a human approves the [pass 15 delta](#pass-15-offline-delta), T083–T089 and review timing, implement the disabled corrections using simulated APIs, clocks and mocked providers. No live tenant, published digest, workflow merge, T033 or T046 needed. |
| Merge disabled | Prove the [inactivity and rollback matrix](quickstart.md#disabled-increment-proof) against the final candidate and current base. Require convergence, passing checks, independent code and spec reviews, resolution of findings and human merge. No approval here authorizes merge. |
| First affected operation | Before any evaluation publication, affected live planning, provisioning, deployment, qualification or activation, whichever comes first, complete all deferred reviews on the resulting revision and resolve findings. Obtain separate human authorization for each action. |
| Deliver | Shared workflow wiring needs its own reviewed PR under XIII. Test the caller contract here; do not depend on that PR to finish default-off code. Before use require the merged trusted caller and merged helpers. Before deployment a second authorized user reviews actual controller code, separate pinned promotion, external exposure and effective scoped rights. This review is outstanding. |
| Deploy and enable | Only separately authorized delivery may publish or provision. Validate FR-004/005 and [#119 FR-023](https://github.com/PerfectThymeTech/allegro/blob/74133b480aa82ab245478714c606bba11c2b0965/specs/119-evaluation-foundation/spec.md#L735-L755) on the normal protected plan/apply. Deploy frozen. Before opening admission require owner-reviewed limits, priced exposure, alerts and escalation. Use normal private connectivity and synthetic smoke checks; record actual outcomes only. |
| Activate | Both #250 and #251 must have accepted implementation and evidence. Retain the release holds in delivery, unfreeze and new admission. No mock, approval of this plan or closure of an issue removes them. |
| Consume | #252 depends on both #119 and #192. It records actual references and qualifies the exact reviewed suite before model integration and before #252 merges. The synthetic/non-personal #183 foundation needs no AI outputs, grants, workflow or live T033. |

## Summary

Build a reviewed image on hosted runners, promote its verified digest
through existing Terraform delivery, then run only the promoted template in
Azure. No private runner, public inference, application data or automatic
model switch. #192 alone owns the allocation; #252 consumes its outputs
through a separately reviewed change. Smoke never clears live T033.

## Technical Context

- **Platform:** existing `int` only, Sweden Central, standard `ubuntu-24.04`
  runners. Terraform 1.17.2, AzureRM 5.15.0, AzAPI 2.14.0 and TLS 4.4.2;
  preserve providers, lock, remote AzureRM state and reviewed `tfplans` blobs.
- **Tools:** Python 3.14 in `code/tools`, pytest, mocked Terraform tests and
  existing CI scans. #192 packages independent smoke on a pinned non-root
  base. #252 packages its own locked transformation and
  reviewed fixtures behind the same synthetic entry contract, not the API.
- **Bounds:** one authorized execution across revisions, one attempt,
  1,800 seconds to stop work and decide, zero automatic retries and at most
  500 model calls. Cleanup may cost more and holds the slot. Fixed
  request and token budgets from [sizing](data-model.md#capacity-and-cost).
  No app quota borrowing. No records in application stores.

## Constitution Check

**Enhanced track (constitution 7.0.0, I/X/XI/XIII).** This revision changes
infrastructure delivery and a trust boundary with material cost. The
[previous design](https://github.com/PerfectThymeTech/allegro/tree/447c02c/specs/192-azure-synthetic-evaluation)
and [its approval](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7752009201)
are historical evidence, not approval of this revision. Keep the full gates.
Only for the revised, unapproved offline scope, propose deferring the three
[domain design reviews](gates.md#proposed-review-deferral) past implementation
and merge. The Azure platform owner is accountable for identity, scope, cost
and recovery (#250); the protected delivery owner for Terraform, networking
and effective access (#251); the evaluation privacy owner for synthetic data,
reporting and the model handoff (#252). All reviews and the deferral decision
are pending. Without explicit human approval of all three deferrals alongside
this design and tasks, obtain the required reviews before approval. See
[documented feasibility](research.md#design-feasibility-and-risk).

The platform owner owns this disabled increment (FR-001–024, SC-001–008)
and the subsequent `int` activation decision with the maintainer. The #252
owner separately owns qualification and any real-data release decision.
No call path, agent behavior or UI changes; call performance and UI checks
are not applicable. Reuse the [operating and rollback procedures](../../docs/runbooks/synthetic-evaluation.md)
and [delivery controls](../../docs/runbooks/terraform-delivery.md) for unchanged
steps; document the new paths with their implementation. No live rollout
is part of this design approval.

| Principles | Before research → design check |
| --- | --- |
| I, II, XV | Azure and managed identity for live work. Reviewed synthetic source, digest, private service calls, no app permissions. External control ingress and controller authority require review. |
| III–VII, XVII | Document interfaces, ownership, diagrams, recovery and alerts. Bounded Python evaluation, no UI, real-time call path or agent tools. Regional structured telemetry only. |
| VIII, IX | Existing root, pinned providers, protected saved-plan apply. Test first with doubles. Only actual delivery and run results establish live outcomes. |
| X, XI, XIII, XIV, XVI | One feature directory. Dedicated workflow delivery required; no changes to shared assets here or to #119 artifacts. Independent reviews, fresh post-analysis approval and human merge. |
| XVIII | Smoke validates plumbing only. Preserve #119 FR-033/SC-014, privacy and release gates. |

Retain [prior decisions](gates.md#proposed-review-deferral) for unchanged
work at `6ca46eab`. No prior approval covers changed cost or restart trust.
Reuse the existing
root, protected review, controller and private record, with no new permissions,
shared workflow edits or changes to other features. Missing provider evidence
blocks provisioning even after implementation approval. Separate approvers
must review any eventual live adapter, access or grant change.

### Why this increment can remain inactive

The [base comparison](research.md#disabled-increment-assessment) covers the
whole PR, not just the new tasks. Keep **all** environments at their existing
settings. No opted-in input, trusted synthetic workflow, release binding,
new job, grant, workflow permission or deployment accompanies merge. The
existing `main` publisher still runs for runtime and management only; neither
image includes the feature. No synthetic content, registry writes or new
publication target are permitted. Keep normal application delivery and
validation working without any synthetic service. A changed Terraform source
fingerprint still requires a fresh reviewed plan, never replay of stale bytes.

Use test-only injected observers, proof sources and publishers. Retain
default-off allocation, frozen admission, both code holds and rejection of
unverified inputs. An opt-in would need a separately reviewed configuration,
trusted caller and live authorization. The admission holds alone do **not**
prevent provisioning. No live plan or publication may be used to prove
eligibility. A new environment or change to any effective path invalidates
the comparison until repeated.

Rollback while inactive is a reviewed source revert of the increment,
retaining unrelated main changes and the original environment files.
Discard stale plan approvals, repeat offline comparison against the prior
version and verify unchanged application behavior. No data migration, remote
write, resource deletion or permission change is required. If any prior
allocation, outstanding operation, new live effect or uncertainty is found,
stop: no deferral, downgrade or `off` workaround. Reopen affected gates,
require independent owner reviews and fresh approval, and reconcile any
live state under the existing separately authorized recovery procedures.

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
   checks, protected approvals, fingerprint, scope of changes and retirement.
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
3. **Synthetic application.** `synthetic_app.tf` pins
   the manual job template on the existing VNet environment: one replica,
   one completion, zero retries, bounded CPU, memory and replica timeout, no ingress, mounts,
   secrets or init containers. Pin digest, supervisor, release, provider
   hostnames and private IPs. Boot can authenticate and await a single claim
   but never initiates evaluation. A replica limit is not a lock.
4. **Control boundary.** `synthetic_control.tf` declares a separate,
   always-on control app with capped replicas, its identity, roles, federation
   and private regional Blob state with DNS. Platform owner maintains
   `code/tools/synthetic_control/` as a separately tested Python artifact
   built and scanned from trusted main, pinned by digest independently of the
   candidate. Isolate raw ARM launch authority from both caller and candidate.
   Only its authenticated control API needs external HTTPS. Verify the
   tenant API registration as a Principle VIII administrative prerequisite
   with owner, preview and rollback in `docs/runbooks/terraform-delivery.md`;
   no directory provider or Graph writes by run jobs. Follow the
   [contract](contracts/evaluation.md#run-control) for conditional admission,
   bodyless Start, exact execution/template check, dedicated identity and
   one authenticated claim. Verify signed receipts against the same binding.
   Persist revocation at dispatch + 1,800 s before launch. Cancel locally
   without GitHub; stop by name as soon as identified. Track remote calls
   separately. Release only on corroborated exit with no pending work.
5. **Protected control.** Main-only `code/tools/scripts/synthetic_publication.py`
   verifies review and provenance; `synthetic_control.py` will submit,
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
   No echo, generated actions or payload logging. For T033 use #252's
   `Deidentifier`, `AzureProviders` and `tests/evaluation/v1.json` through
   its reviewed synthetic target, not a copied prompt or smoke scorer.
   Package and scan before qualification. No application stores or maintenance.
   Live T033 on the exact reviewed SHA and digest precedes the AI portion
   formerly in T046 and #252 merge. Changed heads require requalification.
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

## Mandatory offline corrections

### Pass 15 offline delta

The [clarifications](spec.md#session-2026-12-21) settle the design direction
only. No changes to environment inputs, issuance of privileges, real
authentication wiring, shared workflows or operations. No merge check moves.

1. **Cost (FR-004/005).** Replace the document multiplier in Python `_cost`
   and Terraform `cost_per_case` with the same [per-document ceiling](data-model.md#capacity-and-cost).
   Keep exact arithmetic, existing field names and exposure accounting. Include
   a fixed billing-basis version in the trusted sizing fingerprint computation,
   not a caller switch. Require refreshed pricing evidence and a new fingerprint
   and configuration review even when the nominal price is unchanged.
   Understatement blocks plan and apply; never silently reuse old approval.
2. **Restart (FR-016/019/020).** Use an injected, deployment-owned verifier
   independent of the slot, controller and candidate. It supplies authenticated
   current-version evidence for [restart admission](contracts/evaluation.md#restart-admission-and-cleanup).
   No production proof source is established; fail closed without one.
   Do not extend the Blob lease protocol, trust an in-record digest alone,
   add a store, grant access, or reinitialize state at boot. Replayed
   cancellation, a split write or unverifiable freshness could otherwise
   duplicate work. Quarantine preserves pending charges and the original
   failure deadline; never use timeout as an unlock.
3. **Acknowledgement and late conflict.** Preserve the original controller's
   acknowledgement barrier for work. Independently confirmed binding evidence
   on recovery authorizes at most named cleanup, never resumed evaluation.
   Retire only the completed observation's own marker under a conditional
   write. A conflicting name cannot replace the stored target, suppress its
   eligible Stop or release the slot. Verify exact Stop and no resend after
   uncertain transmission.
4. **Smoke admission.** Require `smoke` in this worker's configuration,
   Terraform precondition, publisher, promotion and launch checks. Reject
   `suite` even with matching metadata. Preserve the generic receipt protocol
   with isolated doubles, not a switch or alternate deployable target.
   Only #252 can introduce the separately reviewed real suite and live T033.
5. **Preservation.** Extend the authenticated baseline, not the caller's
   inputs. Require exact root data inventory and typed values to agree with
   independent observations, prior and planned views and each reported
   change before deriving or rechecking the saved-plan boundary. Invalidate
   older preservation proofs; do not repurpose ordinary delivery or relax
   whole-configuration review.
6. **Configuration.** Replace whole-subtree exemptions with validation of
   exact schema paths. Scan unknown and malformed members recursively even
   on structural failure. Keep errors content-free. This is an offline
   refusal path, not a new telemetry channel.
7. **Interrupted Stop.** Separate durable unsent intent from possible
   transmission under the existing conditional write and fence. Consume
   send eligibility before I/O. The transport may restore it only with
   positive proof of zero bytes and no future send for that attempt.
   Prefer quarantining an unsent request to risking duplicate delivery.
   See [the recovery contract](contracts/evaluation.md#restart-admission-and-cleanup).

Keep permissions, including Language actions, unchanged. Independent provider
evidence and owner review are prerequisites to any change. No new proof
source, network call or automatic migration. Roll back inactive code only;
old or uncertain proofs and Stop state must remain blocked, never rewritten.

**Recovery and owners.** Keep admission frozen on proof loss or stale pricing.
The platform cost owner must replace the rate evidence; Azure identity and
delivery owners must independently establish the authoritative source,
freshness and recovery protocol before any real use. Evaluation/privacy
owners verify target isolation and no payload disclosure. Roll back only
the disabled source under review, never to an underpriced active binding
or earlier slot. Restore no authority by reverting. Uncertain state requires
owner reconciliation, continued quarantine and cost monitoring. See the
[finding assessment](research.md#pass-15-assessment) and [offline verification](quickstart.md#pass-15-regressions).

### Review decisions of 2026-12-18

The [five earlier decisions](spec.md#session-2026-12-18) remain in force
except as explicitly revised above. The [contract](contracts/evaluation.md) separates
deployment initialization from boot, artifact provenance from dispatch
authority, and a receipt from a successful exit. Use the existing private
slot and protected deployment review, not a second store or a new grant.
Model the deployment-only lease acquisition and authenticated promotion
input with injected fixtures; leave real acquisition, issuer wiring and
credential delivery disconnected. Never open a private foundation. The
checked-in `int` already supports external ingress; require that prior state
as well as the proposed setting or refuse. No network change is proposed.

Price both workloads using their own reviewed maxima before accepting
the configuration. Require timely corroborated termination before exposing
or confirming success. Re-run the complete disabled matrix on the resulting
revision. Keep the earlier-of-first-use deadlines, rollback, #250/#251 and
#252 obligations unchanged. **Trusted build provenance is design only**:
neither the new promotion check nor a candidate label proves the source of
an archive. No build-record implementation, publication or live operation.

### Account label compatibility (FR-001/010, US1/AC10, SC-001)

Restore the T005/T021 boundary in `code/tools/scripts/synthetic_evidence.py`.
Use the existing shared `ACCOUNT` full match for `names.model` and
`names.language`: retain the two alphanumeric ends and allow at most 61
interior characters, for 63 total. Both `validate_environment.py` and the
plan/apply evidence checks already use `structure_errors`. Fail there, not
after provisioning. Do not change other name rules, normalize input or
relax `synthetic_protocol.private_host`, its service suffixes or IP pinning.
The [boundary matrix](quickstart.md#offline-after-implementation) tests
otherwise valid labels at both layers with no DNS or Azure calls.

### Original Start operation (FR-011/016/019, SC-003/004)

In `code/tools/synthetic_control/azure.py`, separate authentication and
bounded transport from a narrow operation decoder. Inject a deterministic
test adapter for [the logical contract](contracts/evaluation.md#original-operation-resolution),
not an Azure response schema. The live adapter cannot translate an unverified
202 or make a new operation request; #250 needs the supported mapping and
effective job-scoped permission first. Direct named replies retain their checks.

In `admission.py` conditionally record the original operation before returning
pending. In `execution.py` let the existing monitor perform at most one due
observation per tick, outside the submission request. Keep `observe` pending
without a named GET while unresolved; a supervisor gets no claim. Persist the
bounded poll reservation before I/O and re-read the fence after it. A valid
late ID is useful for cleanup, never a reason to reauthorize. Exercise the
real state machine, conditional writes and HTTP boundaries with doubles,
including the same and unrelated cancellation races, restart and deadline.

### Protected application-only plan (FR-001/002/004/005, SC-001/002/007)

Add a positive classifier to `code/tools/scripts/synthetic_plan.py` and
invoke it from `terraform_delivery.py` on creation and again on the exact
downloaded plan. A pure no-op and a pinned image-only update of the existing
runtime or management app are the narrow offline examples. Use the
[closed comparison rules](contracts/evaluation.md#preservation-only-saved-plans);
never infer safety from absence of an evaluation address in the diff.
Keep the full input fingerprint and independent controller review even if
only an app digest changes. Require the same protected boundary against
fresh evidence at apply. No proof source in live delivery means denial,
not a new identity, a plan-only assertion or a bypass of #251.

Use a read-only synthetic consumer of `local.evaluation_services` to demonstrate
same-root reuse without resources or grants. Real #252 identities, scopes,
effective rights and grant changes need a separate plan and review. No
changes to the ordinary disabled path, shared workflow or provider locks.

### Cross-artifact regression (FR-023/024, SC-008)

Extend `code/tools/tests/test_static_checks.py` to check active requirements,
criteria, plan, task descriptions, contract, quickstart, runbook and handoff
together. Protect the direction of both dependencies, not just issue mentions.
Retain explicitly superseded history and distinguish consumer task numbers
from this feature's own task IDs. See [offline cases](quickstart.md#offline-after-implementation).
