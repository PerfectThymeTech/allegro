---
feature: 121-voice-text-switch
issue: 121
awaiting: human
clarify: in-progress
clarify_rounds: 3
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
review_rounds: 0
updated: 2026-12-15
---

# Gate ledger: 121-voice-text-switch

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

- 2026-12-14 — spec created from issue #121; three NEEDS CLARIFICATION markers from the issue's open questions go to the clarify loop
- 2026-12-14 — clarify round 1: 5 question(s) posted
- 2026-12-14 — clarify round 1: 5 answered, 0 deferred (answers from @marvinbuss in PR comment 7717855826)
- 2026-12-14 — clarify round 2: 5 question(s) posted
- 2026-12-15 — clarify round 2: 5 answered, 0 deferred (answers from @marvinbuss in PR comment 7719184167)
- 2026-12-15 — clarify round 3: 3 question(s) posted
- 2026-12-15 — clarify round 3: 3 answered, 0 deferred (answers from @marvinbuss in PR comment 7727891474)
- 2026-12-15 — clarify round 4: 3 question(s) posted
