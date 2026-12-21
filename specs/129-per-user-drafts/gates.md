---
feature: 129-per-user-drafts
issue: 129
awaiting: human
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: in-progress
analyze_passes: 2
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
review_rounds: 0
updated: 2026-12-21
---

# Gate ledger: 129-per-user-drafts

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Don't mark a gate as passed
on the human's behalf.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |
| `review_rounds` | Rounds of automated review triage on the pull request (decisions are in the PR's triage summary comments) |

## Enhanced review proposal — not approved

Only synthetic, disposable stores and test-host bindings are proposed. No
shipped selector, live provider, real draft data, permissions, retention
change or migration. Undo by reverting the revision. Before merge the feature
owner must attach [disabled parity evidence](quickstart.md#disabled-parity-matrix)
for every environment including upgrade and rollback, plus fixture cleanup.
No deferral of that proof, CI, independent PR reviews or publication checks.

**Activation handoff missing:** the Console draft owner must link an issue
for binding and qualifying personal drafts under [#176](https://github.com/PerfectThymeTech/allegro/issues/176).
The roadmap and [shell-only #295](https://github.com/PerfectThymeTech/allegro/issues/295)
do not cover draft activation. Until linked, the v7 X exception is unavailable.

**Conditional proposal only:** with a linked issue and demonstrated design
isolation, a human may explicitly defer the [listed design reviews](plan.md#isolation-and-review-checkpoints)
with intent approval: identity/security (revocation and access), data/privacy
(lifetime, backups and audit), management/platform (writers, rollback and cost).
Each independent owner must record a revision-specific decision and resolve
findings before first activation or any affected live operation, whichever
comes first. Otherwise require reviews before intent. Uncertain isolation,
irreversibility or a new effect blocks affected work pending evidence, review
and renewed approval. The environment owner authorizes any live action separately.

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-20 — clarify round 1: 5 questions posted
- 2026-12-20 — Specification rewrite requested in [PR #290](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896798017) against #129 as revised 2026-12-20 23:34 UTC. Reset clarify and all later gates; superseded the five unanswered questions from 951fa9e. Preserved owner scope, mandatory updates and advisory overlaps. No decisions inferred or implementation approved.
- 2026-12-20 — clarify round 1: 3 questions posted after rewrite fa040b6 (overlap disclosure, retention and role loss, single shell-to-review flow). Awaiting fresh answers; no prior answers applied.
- 2026-12-20 — clarify round 1: 3 answered, 0 deferred by @marvinbuss in [the rewritten batch](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896975436) (A/A/A). Clarification only, not intent approval.
- 2026-12-20 — clarify passed after 1 round; fresh scan found no remaining questions. Checklist 16/16. Enforcing current role and binding the approved retention rule require design evidence; no new permission, duration or approval inferred.
- 2026-12-20 — plan created or updated: Enhanced (v7 X), disabled across environments. Independent domain review evidence required before intent; no deferral or live authority assumed.
- 2026-12-21 — tasks created or updated: 13 unchecked tasks, tests paired with behavior. No implementation approval.
- 2026-12-21 — analyze pass 1: 2 findings posted as questions against d18e263. A1 HIGH: independent identity/security, data/privacy and management/platform design decisions outstanding (X); no deferral. A2 HIGH: coordinate maintenance publication in T005/T009. All 9 FRs and 5 SCs mapped, 0 accepted risks. Awaiting human input, not approval.
- 2026-12-21 — Analysis pass 1 answered by @marvinbuss [Q1 B, Q2 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897217742). Narrowed plan to synthetic-only and made version coordination repository-wide. Reopened tasks, analysis and approval; no implementation, live action, access, retention duration or deferral approved.
- 2026-12-21 — Tasks revised after pass 1: T005/T009 include default prompt maintenance, marker initialization, conflict reload and disabled parity. T006 isolates composition, T013 compares every environment through rollback. Retained 13 unchecked tasks.
- 2026-12-21 — Analyze pass 2 on 2a39d6b: 1 finding posted as a question. A2 resolved in the design and T005/T009. A1 HIGH remains: link draft activation for a later explicit X decision or supply independent decisions before intent. 14/14 requirements and criteria mapped, 13 tasks, no accepted risks or approvals. Existing maintenance and persistence baseline: 43 tests passed, not proof of future inactivity or races.
