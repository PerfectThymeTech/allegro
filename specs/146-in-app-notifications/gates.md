---
feature: 146-in-app-notifications
issue: 146
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: in-progress
analyze_passes: 1
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 146-in-app-notifications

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

- 2026-12-27 — agent decision (visual): bell after Help with the existing popover, list row and icon tile — the issue names these parts and shows only the bell
- 2026-12-27 — clarify round 1: 3 question(s) posted (P146-C1)
- 2026-12-27 — clarify round 1: 3 answered, 0 deferred — decided by Copilot under @marvinbuss's standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not his personal decisions: https://github.com/PerfectThymeTech/allegro/pull/420#issuecomment-8109597664
- 2026-12-27 — scope compared on resume: issue unchanged; the answers narrow access (no new page for testers) and page-change reads; impacts unchanged, still high-risk
- 2026-12-27 — agent decision Q4: someone with both roles lands on Releases — it is the richer page they may already open
- 2026-12-27 — agent decision Q5: a notification stays after its revision was replaced — it reports what happened, and Releases shows earlier revisions
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 1: 6 findings, all MEDIUM or LOW — spec claimed that other links ask about unsaved work (they don't); plan left out publishes with an access token for a false reason (such a token needs a delegated scope, so it is a person's) and against P146-C1 Q2; the unsaved-work edge case had no test; T005 was labeled US2; the database query is only tested with a stand-in; the event's target page wasn't a stored field
- 2026-12-27 — spec corrected, gates reopened from clarify; no approval existed
- 2026-12-27 — agent decision Q6: opening a row with unsaved work does what the sidebar links do, without a question of its own — no v2 link asks today, and a new question is outside this issue
- 2026-12-27 — agent decision Q7: publishes with an access token, or without a display name, send 'Published by a colleague' — follows P146-C1 Q2 without changing the sign-in code
- 2026-12-27 — clarify rescan after the correction: no remaining questions
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
