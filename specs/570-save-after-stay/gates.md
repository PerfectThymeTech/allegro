---
feature: 570-save-after-stay
issue: 570
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-29
---

# Gate ledger: 570-save-after-stay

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

- 2026-12-29 — agent decision (visual): no visible change, existing question reused, because the repair only removes a surplus question and an error page
- 2026-12-29 — reproduction: 171 tries of the test steps, 114 on Judges and 57 on the configuration page of today; no timeout at the save button; 4 tries on Judges failed one step later with the error page; forced without load in 10 of 10 tries
- 2026-12-29 — clarify round 1: 2 question(s) posted as C570-1
- 2026-12-29 — scope comparison on resume: issue, linked specs 131 and 140 and the diff compared; repair of one documented requirement as before, no new impact
- 2026-12-29 — clarify round 1: 2 answered, 0 deferred
- 2026-12-29 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-29 — design trial, discarded: with the repair 40 of 40 tries with stay and 20 of 20 with leave were right on both pages; without it 20 of 20 and 13 of 13 failed
- 2026-12-29 — failure text trial: the summary of CI showed six different lines for two pages and three button states
- 2026-12-29 — analyze pass 1: 2 LOW wording findings, a story label on T003 and a retired principle in the plan, corrected by the agent as mechanical fixes
- 2026-12-29 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-29 — approved for implementation by @marvinbuss
- 2026-12-29 — approval source: comment 8200193384 on pull request 571, for the design at 5fcf8098, including the visual decision
- 2026-12-29 — scope comparison before the tasks: issue, approved design and diff compared; design unchanged since 5fcf8098, no new impact
