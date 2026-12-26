---
feature: 350-record-turn-latency
issue: 350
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
updated: 2026-12-26
---

# Gate ledger: 350-record-turn-latency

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

- 2026-12-26 — clarify round 1: 3 question(s) posted
- 2026-12-26 — resumed: answers to clarify round 1. Scope compared: issue 350, its linked issues and the design are unchanged; the answers and the plan guidance stay inside the issue. High-risk evidence stays
- 2026-12-26 — spec changed by the answers to clarify round 1 (P350-C1); plan and later gates stay pending
- 2026-12-26 — clarify Q1 to Q3: A. Copilot decided them under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted them [from the account of @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/410#issuecomment-8105378543); they aren't his personal decisions
- 2026-12-26 — clarify round 1: 3 answered, 0 deferred
- 2026-12-26 — agent decision Q4 (FR-010): in a text conversation from before this change, only the turns after it count — the issue leaves out older times, and those turns were never stored
- 2026-12-26 — agent decision Q5 (FR-005): the summary takes at most 1 KiB of the room for single events — the fixed part of a record can already fill its own reserve, and the 32 KiB limit must hold
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created. High-risk track (records keep waiting times; an older runtime can't read a record with timing). The deferral of the privacy design review to #287 is only proposed; it needs an explicit decision at approval
- 2026-12-26 — tasks created: 8 tasks in 4 phases
- 2026-12-26 — plan and tasks completed before analysis: threat, failure and cost table (Principle X), exact data model fields cited in the tasks, edge cases of mixed conversations, truncated records and side-by-side replicas
