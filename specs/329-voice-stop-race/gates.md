---
feature: 329-voice-stop-race
issue: 329
awaiting: agent
clarify: passed
clarify_rounds: 0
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
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 329-voice-stop-race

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

- 2026-12-26 — clarify passed after 0 round(s): the issue and the voice session contract settle every choice. A stop also wins over a goodbye that ends at the same moment, because the issue says always.
- 2026-12-26 — plan created: a cleanly finished reader (a handled stop) decides the result before the goodbye and any failure; every other order is unchanged. Scratch copy: the planned regression failed on the current code and passed with the change.
- 2026-12-26 — tasks created: T001 failing regression, T002 fix, T003 documentation, T004-T005 verification.
- 2026-12-26 — agent decision Q1 (F1, MEDIUM): add Ruff and mypy to the checks of T001 and T002 — each push then passes the static checks on its own. Analyze pass 1 at 74ea1395: no other findings.
