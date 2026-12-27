---
feature: 372-judge-turn
issue: 372
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: pending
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

# Gate ledger: 372-judge-turn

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

- 2026-12-27 — specification created from issue #372
- 2026-12-27 — agent decision (visual): results are the last section of the turn, above Replay as text and Compare with, with the summary beside the heading, then the button and one row per judge — the issue's image shows this order
- 2026-12-27 — clarify round 1: 3 question(s) posted
- 2026-12-27 — resumed: answers to P372-1; scope compared with issue #372, the spec and the full diff: no code yet, access falls away because only editors can judge, everything else applies
- 2026-12-27 — clarify round 1: 3 answered, 0 deferred (P372-1 Q1: A, Q2: B, Q3: A) — decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from @marvinbuss's account, not his personal decisions: https://github.com/PerfectThymeTech/allegro/pull/462#issuecomment-8126757810
- 2026-12-27 — agent decision Q4: judges that read the trace end with an error when the turn has no complete timing, and the others are asked — a judge must not decide from a trace that lacks steps, and an error counts neither as passed nor as failed
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
