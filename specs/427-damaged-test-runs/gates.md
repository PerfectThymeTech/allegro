---
feature: 427-damaged-test-runs
issue: 427
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: pending
analyze_passes: 0
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 427-damaged-test-runs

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

- 2026-12-27 — clarify passed after 0 round(s): issue #427, specs 126 (FR-007) and 139 (FR-013, SC-001) and @marvinbuss's [comment](https://github.com/PerfectThymeTech/allegro/pull/434#issuecomment-8116619840) settle the outcome, scope and exclusions, and nothing visual is new, so no question is open.
- 2026-12-27 — plan created for the fix that is already on the branch. Planning evidence from scratch copies, not the branch: with the three source files of 203686a8 all 4 cases of the three regression tests fail (the restart and the damaged answer time out, both Try it cases raise EvaluationDamaged); with those of 26d48351 all 4 pass.
- 2026-12-27 — tasks created: T001 failing tests, T002 fix.
