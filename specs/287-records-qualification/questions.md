---
feature: 287-records-qualification
gate: analyze
round: 14
status: superseded
---

# Implementation decision after analysis pass 14

The approval question for [design 0883c70](https://github.com/PerfectThymeTech/allegro/tree/0883c70cac42ac2160ce3b41d5d69b2bccb7b877/specs/287-records-qualification)
is superseded by the [2026-12-21 dependency decision](spec.md#session-2026-12-21):
a 3 ms (formerly 1 ms) median paired p95 turn budget, unchanged 0.1 ms frame
limit and test rules, and mandatory production-representative qualification
before activation. [Design cb02ed0](https://github.com/PerfectThymeTech/allegro/tree/cb02ed03c16bf9a146a1aa596713dc8fb23e55c7/specs/287-records-qualification)
adopts it with your analysis answer (Q1: A, isolated test deployment only).
Pass 14 found no unresolved findings; no risks were accepted. The
requirements checklist is 16/16.

## Required independent re-reviews

Before approval, each owner re-reviews the delta and records a decision on
PR #291 with owner, revision, scope, evidence and any blockers
(Constitution XIV).

- **Runtime** (delta 766dcd4 to cb02ed0): the 3,000,000 ns turn
  limit and its integer arithmetic, unchanged frame, coverage, loss and
  parity rules, the #182 pin carrying the #118 amendment, and the
  production-representative prerequisite (refuse-only gate, follow-up F4).
- **Infrastructure/delivery** (delta 766dcd4 to cb02ed0): B1 return-to-off
  proof and no combined provisioning; B2 activation policy, audience recheck
  on every root, one queued concurrency group per environment; B3 the
  activation-candidate commit, derived-off delivery, the enabled-state and
  baseline rule and stop confirmation; the production-representative gate
  and FR-008's scope to checked-in environments.
- **Security/privacy** (delta 766dcd4 to cb02ed0): B1 audience sources
  including directory app-role assignments, fixed while recording is on,
  identity-script refusal, stop path on mismatch, the activation policy's
  trust anchor (merge control on `main`), and the isolated
  production-representative run (synthetic data, no caller audience).

## Q1: Implementation decision

**Question:** After all three re-reviews are recorded without blockers, do you approve the spec, plan and tasks at cb02ed0 for implementation?

Why it matters: Approval starts implementation of the two controls. It does
not move a required check, complete T065, qualify a candidate or authorize
live testing, the production-representative run, deployment, activation,
release or merge. Activation still needs follow-ups F1 to F4.

**Recommended:** Option A: the revised design resolves every review blocker,
adopts the accepted budget and a fresh analysis pass found nothing unresolved.

| Option | Description |
| --- | --- |
| A | After the re-reviews, `@copilot approve` with links to the decisions |
| B | `@copilot Q1: B` and describe the requested changes |
