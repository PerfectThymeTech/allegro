---
feature: 564-condensing-keeps-speech
issue: 564
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-29
---

# Gate ledger: 564-condensing-keeps-speech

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

- 2026-12-29 — clarify passed after 0 round(s): the full scan found no open choice. Issue 564 decides the order, the limits, the mark for missing words, the case with nothing recorded and the sequence after pull request 558
- 2026-12-29 — clarify rescan after a correction of the entry limit edge case: condensing always frees at least one entry, so it cannot exceed that limit. No open choice, no other change
- 2026-12-29 — plan created or updated
- 2026-12-29 — tasks created: 2 tasks
- 2026-12-29 — analyze pass 1: one low finding, the plan did not say that the mark for missing words and the condensing cannot overlap. Checked in the code and added to the plan by the agent, no change of scope or tasks
- 2026-12-29 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-29 — implementation approval posted as question 1. The first task also waits until pull request 558 is in main
- 2026-12-29 — resumed: approval answered, next task T001. Pull request 558 is in main and main is merged into the branch
- 2026-12-29 — scope compared on resume: issue, approved design at 5f90fe4 and full diff match, no new impact. The final condense of pull request 558 keeps the words of an open request that are in the new history, so the plan fits without a change
- 2026-12-29 — approved for implementation by @marvinbuss: design at 5f90fe4, https://github.com/PerfectThymeTech/allegro/pull/565#issuecomment-8194401116
