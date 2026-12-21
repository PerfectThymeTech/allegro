---
feature: 287-records-qualification
gate: analyze
round: 1
status: answered
---

# Answered: analysis pass 1

The [runbook answer](https://github.com/PerfectThymeTech/allegro/blob/1f1f47d55857cabe02445aaae43ec0bd72c6205f/specs/287-records-qualification/questions.md)
is recorded in [FR-010](spec.md#clarifications). The four pre-rewrite
questions remain superseded. These two new decisions concern the
[design at 1f1f47d](https://github.com/PerfectThymeTech/allegro/tree/1f1f47d55857cabe02445aaae43ec0bd72c6205f/specs/287-records-qualification).

[Maintainer answers on PR #291](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7897162613):
**Q1: A, Q2: A**. Design decisions only. Independent runtime, infrastructure
and security/privacy design reviews are still needed before intent approval.

## Q1: Scope of the activation decision

**Question:** How should delivery determine which callers the owner's authorization must cover? (A1, HIGH; FR-009, T008)

Why it matters: [#182 sets one switch for the runtime](https://github.com/PerfectThymeTech/allegro/blob/d758e53f30de6b06092bdccb173afb2cfc8a76c3/code/infra/terraform/app_environment/container_apps.tf#L47-L57).
The [candidate record](data-model.md) names an audience but not its source.
A dispatch label or token audience does not prove which callers are affected.

**Recommended:** Option A: Require authorization for the entire verified reach of the target runtime. Deny a narrower or unknown scope.

| Option | Design change |
| --- | --- |
| A | Bind the effective runtime and its reviewed routing scope to the candidate and decision in the model and contract. Test narrower approvals, unknown routes and routing drift at plan and apply in T008. |
| B | Deny activation on shared runtimes entirely. Require independent proof of an already isolated target and bind its full audience in T008. No new isolation infrastructure here. |
| Short | Propose another enforceable rule in ten words or fewer. |

## Q2: Pinned benchmark handoff

**Question:** How should the two PRs supply the per-side samples required for the offline rehearsal? (U1, HIGH; FR-005–007, T007/T009)

Why it matters: [The pinned benchmark](https://github.com/PerfectThymeTech/allegro/blob/d758e53f30de6b06092bdccb173afb2cfc8a76c3/code/backend/tests/load/test_record_capacity.py#L1130-L1162)
prints deltas and spread, not the [required measurements](contracts/qualification.md).
The plan assumes an exporter, but T007 has no pinned producer to test against.
Fixtures alone cannot demonstrate integration.

**Recommended:** Option A: Have the #118 owner supply a reviewed test-only exporter on #182 before T007 integration. Keep both original timing assertions and all correctness checks.

| Option | Design change |
| --- | --- |
| A | Make a pinned producer revision and matching contract tests explicit prerequisites in the plan, T007 and T009. Develop the verifier with fixtures meanwhile; neither PR needs to merge first. |
| B | Have #287 own a test-only adapter against a reviewed result interface exposed by #118. Add adapter tests and pin that interface before T007; do not copy the workload or parse logs. |
| Short | Propose another verified sample source in ten words or fewer. |

Neither option qualifies a candidate, moves the current gate or completes T065.
