---
feature: 139-judge-scoring
issue: 139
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
updated: 2026-12-27
---

# Gate ledger: 139-judge-scoring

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

- 2026-12-27 — agent decision (visual): Try it card in a third column right of the editor, below it on narrow screens — it is what the issue's images show and what #131 Q1 left room for
- 2026-12-27 — agent decision (visual): one diagram, from a finished conversation to a stored result — scoring crosses two apps and two stores
- 2026-12-27 — clarify round 1: 5 question(s) posted (P139-C1)
- 2026-12-27 — resumed: clarify round 1 answers; scope compared with the issue, the approved design (none yet) and the diff (artifacts only): the issue is unchanged, the answer comment adds the two open points of #414
- 2026-12-27 — clarify round 1: Q1-Q5 decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/pull/418#issuecomment-8109673971), 0 deferred; no person answered them one by one
- 2026-12-27 — agent decision Q6: Correct handover counts the expected agent as reached when it took part at any point — the issue asks for reaching it, not for ending there
- 2026-12-27 — agent decision Q7: Correct handover fails when the tested revision has no expected agent — a missing specialist is what the rule should find
- 2026-12-27 — agent decision Q8: runs without remembered judges are not scored — no environment has any
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan and tasks written: 11 tasks; agent decision (visual): Try it as third column, one diagram — as in the spec
