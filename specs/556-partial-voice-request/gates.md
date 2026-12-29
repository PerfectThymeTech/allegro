---
feature: 556-partial-voice-request
issue: 556
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-29
---

# Gate ledger: 556-partial-voice-request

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

- 2026-12-29 — clarify passed after 0 round(s): the full scan found no open choice. Issue 556 decides the behavior, the late words, the test and the place of the fix. Assumptions, to be confirmed with the approval: earlier words that never became a request count to the next request, as the runtime already does it, only the last entry of a request gets the mark, and the mark stays when the missing words arrive later
- 2026-12-29 — plan and tasks written: two tasks. The planned fix was tried in a scratch copy outside the repository. research.md has the results and what the trial did not cover
- 2026-12-29 — analyze passed after 1 pass(es): no finding, 2 tasks, all requirements covered. Waiting for approval
- 2026-12-29 — approved for implementation by @marvinbuss: Q1 A for the design at 1a3dff9, https://github.com/PerfectThymeTech/allegro/pull/558#issuecomment-8190112391
- 2026-12-29 — scope reassessed before T001: main merged with 550. Issue, approved design and names of the changed functions are the same, 546 and 552 were already in the base of the design. Scope unchanged
