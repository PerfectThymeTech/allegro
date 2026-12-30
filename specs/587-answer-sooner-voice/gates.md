---
feature: 587-answer-sooner-voice
issue: 587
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
updated: 2026-12-30
---

# Gate ledger: 587-answer-sooner-voice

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

- 2026-12-30 — agent decision (visual): one corrected sentence in the Handovers tab of Routing, without a diagram — the list and its layout stay right, only the reach changes
- 2026-12-30 — clarify round 1: 5 question(s) posted
- 2026-12-30 — resumed: merged main with issue 590 without conflicts, and compared the issue, the specification and the diff. Scope and impacts are unchanged
- 2026-12-30 — clarify round 1: 5 answered, 0 deferred. The reply names no presentation ID; P587-C1 is the only list ever posted, the reply came after it and answers every question by its number
- 2026-12-30 — agent decision Q6 (clarify): after a spoken sentence, a tool or a handover starts a new wait with the usual remarks — a slow tool would otherwise leave the caller in silence
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — clarify reopened for decision Q7, before the plan was written
- 2026-12-30 — agent decision Q7 (clarify): the logged time ends at the answer after a tool or a handover, not at a sentence spoken before it — a remark is not an answer, and the time never looks shorter than it is
- 2026-12-30 — clarify passed; fresh scan after decision Q7 found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
