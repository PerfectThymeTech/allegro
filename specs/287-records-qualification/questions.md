---
feature: 287-records-qualification
gate: analyze
round: 17
status: answered
---

# Design decisions after analysis pass 17

Respond on PR #291, for example `@copilot Q1: A, Q2: A`. These are design
answers only, not approval. The [previous approval question](https://github.com/PerfectThymeTech/allegro/blob/970ff29ec6227d8dcbfc51d468bd51d7ea00fc47/specs/287-records-qualification/questions.md)
remains superseded.

## Q1: When to bind delivery evidence

**Question:** How should the native reports bind the candidate when trusted delivery computes the return-to-off proof only after measurement? (I1, HIGH; FR-004, FR-007–009; T006–T008)

Why it matters: The [producer contract](contracts/qualification.md#producer--verifier-fr-005007)
requires every [candidate field](data-model.md), including the full audience
and return-to-off proof. The [plan](plan.md#qualification-and-activation-us2-fr-005009)
resolves them in step 2, after the isolated native jobs in step 1. The
exporter cannot supply that proof, and a placeholder cannot establish it.

**Recommended:** Option A: Separate the measured inputs from the trusted delivery proof. Keep the full binding mandatory before authorization.

| Option | Change to model, contract, plan and tests |
| --- | --- |
| A | Bind reports to the publisher receipt, source, digest, deployment revision, environment, reviewed configuration fingerprint and policy. Trusted verification checks those inputs, adds the independently resolved effective settings, audience and return-to-off proof, and binds the complete result to the decision. Reject mismatches and recheck before apply. |
| B | Add a trusted plan-only step before measurement. Give the native jobs only an immutable reference to its candidate record, then recompute and compare the full binding at verification and delivery. |
| Short | Propose another binding without giving measurement jobs delivery access. |

## Q2: Evidence for endpoint isolation

**Question:** How should the gate prove that the synthetic target does not use a checked-in environment's endpoints? (U1, HIGH; FR-009, SC-004; T008–T009)

Why it matters: T008 and the [rehearsal](quickstart.md) require refusal
for a shared endpoint. The [F4 contract](contracts/qualification.md#production-representative-result--gate-fr-009)
allows endpoints to be excluded from projection `v1`, but its separate
isolation record does not require observed endpoint bindings. Identical
text and live model tiers alone cannot show which services the runtime used.

**Recommended:** Option A: Verify isolation separately from performance equivalence. Require observed, target-owned service bindings and refuse unverifiable evidence.

| Option | Change to the F4 interface and T008 tests |
| --- | --- |
| A | Have the verifier resolve the running target's management, data store, text and live endpoints to resources in its declared isolated scope at both reads. Require private evidence of those bindings and reject shared, missing or unresolved destinations with `provenance`. |
| B | Pin an exclusive endpoint-to-resource inventory per target in the reviewed policy. Require observed bindings to match it and verify disjointness from every checked-in environment. Deny missing or stale mappings. |
| Short | Propose another way to verify endpoint isolation without trusting echoed inputs. |

## Independent re-review after resolution

Review the [delta from cb02ed0 to 970ff29e](https://github.com/PerfectThymeTech/allegro/compare/cb02ed03c16bf9a146a1aa596713dc8fb23e55c7...970ff29ec6227d8dcbfc51d468bd51d7ea00fc47)
and the resulting corrections. Record each independent decision on PR #291
with owner, exact revised design SHA, scope, evidence and blockers before
implementation approval.

- **Runtime:** Observed digest serving all traffic at both reads and portable
  projection `v1` (including text and live deployments). The isolated Linux
  run covers all five modes and both boundaries in addition to native Windows
  and Linux. Preserve 3 ms/turn, 0.1 ms/frame, exact loss and full parity.
- **Infrastructure/delivery:** B4's separately authorized declared set,
  partial-set recovery with recording off and no combined activation. B5's
  policy-only target, refusal by normal delivery, observed comparison to the
  enabled plan and separate target-side and delivery-side isolation checks.
- **Security/privacy:** Synthetic driver only, restricted ingress, separate
  identities and state, cleanup, assignment checks and current/previous permit
  key hashes. Recheck federated issuers and subjects via Graph and Resource
  Manager, refusal on unreadable reach, F3 reconciliation and both identity
  script guardrails, including confirmed absence during bring-up.
