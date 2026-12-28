---
feature: 172-quality-new-failures
issue: 172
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

# Gate ledger: 172-quality-new-failures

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

- 2026-12-28 — scope: spec records the issue and the notes in its first comment, decided by Copilot under the standing instruction; read against the code of copilot/feature-console-v2-run-single-case at 0b70d1e
- 2026-12-28 — agent decision (visual): one small text label in each row of today's list, the live pass rate beside the draft's numbers, one sentence instead of labels without a live run, expected outcome and link above the conversation — the issue asks for today's list and dialog, and its image shows only the idea
- 2026-12-28 — clarify round 1: 1 question(s) posted (P172-C1)
