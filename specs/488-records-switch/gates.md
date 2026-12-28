---
feature: 488-records-switch
issue: 488
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: in-progress
analyze_passes: 0
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 488-records-switch

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Mark a gate as passed only
after its requirements are met. *Who decided* in `REVIEW.md` says what counts
as a person's answer or approval.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-28 — agent decision (visual): the runbook starts with one table of the four combinations of the two values — one look shows what each value does
- 2026-12-28 — clarify round 1: 2 question(s) posted (R488-1)
- 2026-12-28 — resumed: main merged (1c8f62e, framework 2.4.0). Scope compared with issue #488, constitution X and the published spec: unchanged, high-risk
- 2026-12-28 — correction: the published text of Q1 offered another answer in up to five words, but its record left the option out; added as Short
- 2026-12-28 — clarify round 1: 2 answered, 0 deferred. Q1: agent review before int, another person's review before other people or real callers. Q2: A. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss (https://github.com/PerfectThymeTech/allegro/pull/489#issuecomment-8155890972). Not a personal decision of his
- 2026-12-28 — agent decision Q3 (clarify): the agent's review comes before the first of the two values — the storage value already grants access and can't be taken back
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan and two tasks written; the design was tried on a copy with mocked providers first (research.md, R1)
