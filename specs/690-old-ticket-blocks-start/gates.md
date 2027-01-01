---
feature: 690-old-ticket-blocks-start
issue: 690
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2027-01-01
---

# Gate ledger: 690-old-ticket-blocks-start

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

- 2027-01-01 — clarify passed after 0 round(s): the full scan found no open choice. Issue 690 decides which tickets count, the longest time, the limit of three seconds, the checks that stay, the four ages of the test and the scope
- 2027-01-01 — plan written: the fault and the planned fix were tried in a scratch copy outside the repository. research.md has the results and what the trial did not cover
- 2027-01-01 — tasks written: two tasks, the failing tests and the fix
- 2027-01-01 — analyze pass 1: 1 finding, F1 (MEDIUM). No test covers that a ticket of another session does not count for the time limit of a connection
- 2027-01-01 — agent decision Q1 (F1, MEDIUM): add this test to T001 — removing the check of the session broke no test in the trial, and the check decides whose ticket sets the limit
- 2027-01-01 — analyze passed after 2 pass(es): no open finding, 2 tasks, all requirements covered; waiting for approval
- 2027-01-01 — approval requested in Q2 for the design at 8371783
- 2027-01-01 — approved for implementation by marvinbuss (Q2: A, design 8371783, with agent decision Q1 and the choices that the question names): https://github.com/PerfectThymeTech/allegro/pull/691#issuecomment-8280605982
