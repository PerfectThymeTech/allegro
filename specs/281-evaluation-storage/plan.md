# Implementation plan: private empty storage only

**Branch:** `copilot/feature-console-v2-evaluation-foundation` · **Date:** 2026-12-18 · **[Spec](spec.md)**

## Summary

Reduce the [combined draft](https://github.com/PerfectThymeTech/allegro/tree/5d3a3e59bc3b3c46b9487f6f2db550c265f70fed)
to one additive, empty storage increment. This is a proposal, not a claim
that the current branch is already routine. Owner: evaluation team. Parent
design: `4136d3a7` under #119. Deployment owner after main: @marvinbuss.
No new service, caller-facing behavior, Azure invocation or feature flag.

## Provisioning boundary

Terraform 1.17.2, existing locked providers and `app_environment` root;
Python tooling for input validation. Keep the explicit `int` selection
in Sweden Central. Narrow it to the [storage contract](contracts/evaluation.md).
No environment-name tests in modules. The optional input defaults absent;
the reusable Cosmos module defaults evaluation storage off.

```mermaid
flowchart LR
    I[Explicit int selection] --> R[Application infrastructure]
    R --> A[New private storage account]
    A --> B[Blob service]
    B --> C[Empty private container]
    R --> E[Private endpoint]
    E --> A
    E --> D[Existing private DNS zone]
    R --> S[Existing private Cosmos account]
    S --> T[Three empty containers]
```

Arrows describe configuration, not data flow or access. The exact
[seven addresses](data-model.md) are the only permitted additions.
Preserve the existing state and bootstrap roots. No data-plane client,
secret, identity or role is needed. Return the endpoint ID for the existing
environment check; do not change the list of secrets or application settings.

## Change plan after approval

Use `931e6302` as the review baseline and recompare with the then-current
main before editing. Remove only evaluation-specific deltas. Preserve
unrelated changes, especially management profiling, Mermaid validation,
Windows cleanup and publication checks. Do not deploy or use the current
mixed tree as a baseline for any live transition.

1. **Reduce the draft atomically.** Remove the `code/evaluation/` project,
   OpenAPI draft and application wiring, management client and optional
   signing/fingerprint changes, evaluation E2E journey, registration in
   test tiers, image builds, scans and audit lists. Remove only tests and
   documentation exclusive to that discarded behavior. Reinstate main's
   checks for retained projects, including all locks, identity tests and
   profiling. No dormant model, API, grant or delivery path may remain.
2. **Retain storage alone in the same change.** Strip workload inputs,
   settings, monitoring, role logic, assignments, directory changes, signing,
   secret references, digest conditions, jobs and application resources.
   Remove, rather than default-disable, the lifecycle policy and cleanup
   authority. Restore the original `data_roles` allowlist and assignment
   semantics; the optional containers must **not** become grant targets.
   Set no TTL for the three empty containers. Do not change the base five.
   Validate the original input before any Terraform conversion can hide an
   extra field. Keep endpoint/DNS integration and provider locks.
3. **Prove the final boundary** against [the matrix](quickstart.md), including
   negative tests for unexpected inputs, resource additions, permission
   changes and automatic expiry. Keep validation and updated documentation
   in the same commit as each affected change, never in a later repair.

The prior [service and task history](https://github.com/PerfectThymeTech/allegro/blob/5d3a3e59bc3b3c46b9487f6f2db550c265f70fed/specs/119-evaluation-foundation/tasks.md)
is the recovery source for future, separately approved implementation,
not code to publish in this increment. [#273](https://github.com/PerfectThymeTech/allegro/issues/273)
retains Option A, independent reviews, restricted lifecycle, verified purge,
minimum permissions, trust, audit, alerting, rollback and activation.
No intake even for synthetic samples before those controls. Parent #119
retains outstanding application work. #252 retains model and real-data
qualification. No #193 outputs, permissions or workflow changes.

## Routine eligibility and exit conditions

**Enhanced infrastructure, proposed routine subset (VIII/X/XI), no review
deferral.** Ordinary maintainer approval of this design and tasks is for
offline implementation only. Classify the whole change, not its label.
Before claiming eligibility require:

- Isolated, access-controlled, encrypted, locked state and a designated
  non-production target. No fork privileges or delivery credentials for PR
  code. Verify subnet capacity, existing private zone and account-name
  availability through separately authorized checks, not assumed values.
- No new effective audience. Review inherited account-level permissions,
  private routes and DNS scope as well as explicit assignments. No widening
  of access on the shared Cosmos account, change to backup settings on
  existing stores or impact on current workloads.
- A recorded owner, duration, cleanup date and cost ceiling with currency.
  Bound endpoint hours and traffic, storage, transactions and Cosmos usage
  against it. Seven addresses are a scope bound, not a monetary limit.
  No live budget or isolation proof is asserted by this proposal.
- Compare the exact change set with the allowlist. Stop on drift, missing
  proof, existing inventory, pending deletion, mixed actions, uncertain
  isolation, material cost, expanded access or irreversible effects. Require
  affected independent reviews and fresh approval **before** such work;
  do not hide effects through targeted apply or deletion of old state.

**Failure and recovery.** On partial provisioning stop and inventory the
recorded changes. Leave storage private and empty; never grant access to
diagnose it. Revert unapplied configuration without touching state. For
applied resources, verify emptiness, exclusive ownership and no dependencies;
only separately reviewed cleanup may remove the exact new resources.
Otherwise retain and escalate. Never infer that omission is permission to
destroy resources, weaken safeguards or reset deletion clocks.

## Constitution check and delivery

I–IV, VIII and XVI: use the existing private Azure boundaries and pinned
modules. No extra service, data reader or store beyond the scoped resources.
[Research](research.md) records threats and rejected alternatives.
IX–XV: tests first, complete CI, supply-chain checks, independent code
and spec review, convergence, safe defaults and human merge remain mandatory.
No call path, UI, agent or model behavior is added.

VIII permits an authorized maintainer's deliberate invocation for a
reviewed scope, target and exact commit **only** with independent trusted
automation enforcing least privilege, cost and effects, binding the saved
plan to the run, inputs, target and commit, applying only that plan and
verifying the result. Failure or drift stops the run. Existing
[protected main-only delivery](../../docs/runbooks/terraform-delivery.md#protection)
still requires independent planning and separate exact-plan/apply review.
Keep these protections. No routine automation or deployment is authorized
here. Distribution under XV is not deployment, activation or release.
