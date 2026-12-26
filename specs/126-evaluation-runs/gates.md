---
feature: 126-evaluation-runs
issue: 126
awaiting: human
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 126-evaluation-runs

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

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-26 — specified from issue #126; scope compared with the issue, #119, #118 and PR #182 at f5f116c
- 2026-12-26 — clarify round 1: 5 question(s) posted as P126-1
- 2026-12-26 — clarify round 1: Q1-Q5 decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/pull/359#issuecomment-8085955440), 0 deferred; no person answered them one by one
- 2026-12-26 — agent decision Q6: an unreachable runtime counts as full — no conversation has started
- 2026-12-26 — agent decision Q7: check the revision again before an item counts as finished — every finished item belongs to the recorded revision
- 2026-12-26 — agent decision Q8: one audit record for the start and one for the end of a run — one rule for every run
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan and tasks written: high-risk evidence, 6 tasks in 3 phases; phase 3 waits for #182
- 2026-12-26 — analyze pass 1: F1-F5 and F7-F9 (MEDIUM or LOW), F6 (LOW); no CRITICAL or HIGH
- 2026-12-26 — agent decision Q9 (F1-F5, MEDIUM): correct references, phase names, permits and the diagram in plan, tasks and quickstart — the documents must agree; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
- 2026-12-26 — agent decision Q10 (F6, LOW): cancelling a run that already stopped changes nothing — its running items already end; spec rescanned, no open questions; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
- 2026-12-26 — agent decision Q11 (F7-F9, MEDIUM): check before every attempt, send nothing while the run can't be stored, and try again only on a 503 of the gateway — no turn starts after a cancel or twice; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
- 2026-12-26 — analyze passed after 2 pass(es) at c5a2f7a, no findings left; waiting for approval
- 2026-12-26 — approval question Q12 posted as P126-2
