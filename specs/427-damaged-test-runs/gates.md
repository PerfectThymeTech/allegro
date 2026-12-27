---
feature: 427-damaged-test-runs
issue: 427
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
implement: done
converge: in-progress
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
- 2026-12-27 — agent decision Q1 (F1, MEDIUM): explain the lightweight track in the plan — the spec also names two requirements of spec 139, but it is one fault, and the gates ask for no research or data model
- 2026-12-27 — agent decision Q2 (F2, LOW): write out the three paths in the check of T002 — a placeholder can't be run
- 2026-12-27 — agent decision Q3 (F3, LOW): name the existing outage tests for FR-005 in T002 — the behavior is already tested and the code stays as it is
- 2026-12-27 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-27 — approval requested as Q4 for the design at 04cf4f91
- 2026-12-27 — approved for implementation by @marvinbuss's account [Q4: A](https://github.com/PerfectThymeTech/allegro/pull/434#issuecomment-8117124946) at 04cf4f91: spec, plan and T001-T002, including agent decisions Q1-Q3. Decided by Copilot under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685); not a personal decision by him. No merge.
- 2026-12-27 — scope reassessed at the resume: issue #427, FR-007 of spec 126, FR-013 and SC-001 of spec 139 and the design are unchanged since 04cf4f91; main has nothing new since the last merge, and the diff holds the fix, its tests, two lines in docs/architecture.md and this feature's artifacts. No gate reopens.
- 2026-12-27 — reproduction {"requirement":"specs/126-evaluation-runs/spec.md#FR-007","test":"code/management/tests/integration/test_evaluation_runs.py::test_a_damaged_run_doesnt_stop_the_others_after_a_restart","revision":"snapshot:968b07a6885e0c62b1853107fe74cdadcea2fb8d423209981a4b2d64434f3332","expected":"Damaged stored data of a test run affects only that run or conversation: after a restart the other runs continue, their conversations can be tried, and the other conversations of a run are scored.","actual":"The runs after the damaged one never end after a restart, so the test times out.","result":"fail"}
- 2026-12-27 — T001 done: with the three source files of 203686a8 all 4 cases fail for the named reasons: the damaged run after a restart and the damaged answer time out, both cases of the damaged run in Try it raise EvaluationDamaged (4 failed, 91 deselected)
- 2026-12-27 — regression {"requirement":"specs/126-evaluation-runs/spec.md#FR-007","test":"code/management/tests/integration/test_evaluation_runs.py::test_a_damaged_run_doesnt_stop_the_others_after_a_restart","revision":"snapshot:9947a1fa70e3c98e1afeb8417a3d5a069e1a3518bb146498f7c2e7f6aaa98467","expected":"Damaged stored data of a test run affects only that run or conversation: after a restart the other runs continue, their conversations can be tried, and the other conversations of a run are scored.","actual":"Damaged stored data of a test run affects only that run or conversation: after a restart the other runs continue, their conversations can be tried, and the other conversations of a run are scored.","result":"pass"}
- 2026-12-27 — T002 done: the three source files are identical to 26d48351; the regression passes in all 4 cases, both changed test files pass (95 passed) and ci.py check passes (1955 passed, 9 skipped)
- 2026-12-27 — scope reassessed on the full diff: issue #427, the restored requirements and the design approved at 04cf4f91 are unchanged (only ticks differ); the code and tests equal a55849ed, and nothing is outside the approved scope. No gate reopens.
- 2026-12-27 — implementation complete
- 2026-12-27 — converge pass 1 started: full; approval authenticated against [Q4: A](https://github.com/PerfectThymeTech/allegro/pull/434#issuecomment-8117124946) at 04cf4f91, no design drift; main has nothing new
