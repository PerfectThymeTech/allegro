---
feature: 287-records-qualification
gate: analyze
round: 20
status: open
---

# Implementation decision after analysis pass 20

[Design 22df5551](https://github.com/PerfectThymeTech/allegro/tree/22df5551856451878ea7e24f6ac4e2be8338e85e/specs/287-records-qualification)
fixes the three blockers from the reviews of `27aecfc`. Targeted analysis
pass 20 found nothing unresolved and there are no accepted risks. The
3 ms/turn and 0.1 ms/frame limits, all five modes, both boundaries and
isolated synthetic qualification are unchanged.

## Required independent rechecks

Only the [delta from 27aecfc](https://github.com/PerfectThymeTech/allegro/compare/27aecfc3104600aac61860b3c43771451bc0558b...22df5551856451878ea7e24f6ac4e2be8338e85e)
needs a recheck. Each owner records a decision on PR #291 with owner,
revision, scope, evidence and any blockers (Constitution XIV).

- **Runtime (B1, B2):** the contract's *Observed running configuration*,
  *Measurements* and *Gate* bullets, FR-009, the matching T008 cases and the
  quickstart rows.
- **Infrastructure/delivery (B6):** the contract's provisioning section, the
  return-to-off proof, FR-004, the matching T002 and T008 cases and the
  quickstart rows.
- **Security/privacy:** the [approval of 27aecfc](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7943622769)
  is reused. The delta adds reads of the isolated target and a stop that
  creates and grants nothing; its notes are recorded at their follow-up
  checkpoints in the plan.

## Q1: Implementation decision

**Question:** After both rechecks are recorded without blockers, do you approve the spec, plan and tasks at 22df5551 for implementation?

Why it matters: Approval starts implementation of the two controls. It does
not move a required check, complete T065, qualify a candidate or authorize
provisioning, the production-representative run, deployment, activation,
release or merge. Activation still needs follow-ups F1 to F5; F2 must also
remove the runtime's dependency on the module that holds the records set.

**Recommended:** Option A: the three review blockers are corrected, and
targeted analysis found nothing unresolved.

| Option | Description |
| --- | --- |
| A | After the rechecks, `@copilot approve` with links to the decisions |
| B | `@copilot Q1: B` and describe the requested changes |
