---
feature: 478-five-calls-settle
issue: 478
awaiting: human
clarify: pending
clarify_rounds: 0
plan: pending
tasks: pending
analyze: pending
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

# Gate ledger: 478-five-calls-settle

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

- 2026-12-28 — reproduced in a scratch copy: five settlements in step in every round, four tries: one of five gives up; with only the first read in step all five succeed
- 2026-12-28 — tries needed in step for five calls: 5 for settle, fence and heartbeat; release writes twice, so with 8 one of five fails and with 10 all succeed; reserve not probed
- 2026-12-28 — failed run 52235843761: not the retry limit. The calls of that test share one event loop and its store never yields; 0 version conflicts measured. A fifth settlement 0.25 s late gives the same result (four stopped, fifth cleanup_pending in about 1 ms); 0.18 s late passes. Why it was late in CI is not proven
- 2026-12-28 — clarify round 1 published as P478C1: Q1 failed load test, Q2 number of tries
