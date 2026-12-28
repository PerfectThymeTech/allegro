---
feature: 500-records-off-state
issue: 500
awaiting: human
clarify: passed
clarify_rounds: 0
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
updated: 2026-12-28
---

# Gate ledger: 500-records-off-state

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

- 2026-12-28 — agent decision (visual): one existing empty state per page, on the Overview in place of all cards that need records and of the time range; issue 500 names the pattern of Quality and asks to say it once
- 2026-12-28 — scope: specs 147 FR-005 and 148 FR-008 ask for an error with Retry when records aren't set up; issue 500 replaces that part, so intentChanged is yes
- 2026-12-28 — clarify passed after 0 round(s): the full scan found no open choice, because issue 500 decides behavior, code and status
- 2026-12-28 — analyze pass 1: two LOW findings, fixed by the agent: T002 named a condition that doesn't apply (the aggregate and live tests cover only store failures), and T003 and the quickstart missed test_overview_kpis_state.py
- 2026-12-28 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-28 — approval requested for the design at f16f239
