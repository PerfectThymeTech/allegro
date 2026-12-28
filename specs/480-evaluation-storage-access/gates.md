---
feature: 480-evaluation-storage-access
issue: 480
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 3
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 480-evaluation-storage-access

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

- 2026-12-28 — agent decision (visual): update the existing architecture diagram with the console's access as a dashed part that exists only when switched on — no page changes, and the diagram says today that nothing has access
- 2026-12-28 — clarify round 1: 2 question(s) posted
- 2026-12-28 — scope compared with issue 480, the answers and the full diff: unchanged, feature artifacts only
- 2026-12-28 — clarify round 1: 2 answered, 0 deferred. Q1 A (both reviews deferred to issue 273, due before the value is first set) and Q2 A (an expired audit record may be written again; documented), presentation P480-C1. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/482#issuecomment-8144974552; not personal decisions of his
- 2026-12-28 — disabled increment: the independent security and privacy reviews of the switch, its access and its expiry are deferred to issue 273, which also tracks the activation. Rationale: off by default and in every environment, reversible while off. Planned proof: plan comparisons without the value and with false, and a test that no environment file sets it. Owner: the maintainer; the reviewers aren't named yet. Due before the value is first set anywhere
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — scope comparison: the plan covers the issue, both answers and the maintainer's plan notes. One part goes beyond them: a third exception in terraform_delivery.py, because the pipeline refuses today to delete the four grants, so FR-010 couldn't be met. It weakens a protection against deletions, so it is asked with the approval and not settled by the agent
- 2026-12-28 — plan created or updated
- 2026-12-28 — tasks created or updated
- 2026-12-28 — analyze pass 1: 0 CRITICAL, 0 HIGH, 0 MEDIUM, 3 LOW. No choice in them: C1 LOW, T002 names the two existing tests that forbid the switch and says that all others stay unchanged; I1 LOW, the README of the evaluation-storage module is on the list too; U1 LOW, the runbook says that a console image with this change comes before the value. Spec unchanged
- 2026-12-28 — analyze pass 2 at 374746d: 1 CRITICAL, 0 HIGH, 1 MEDIUM, 0 LOW. Pass 1 missed both, and its entry above should have named the first: it was already noticed while reading
- 2026-12-28 — analyze pass 2, no choice in them: D1 CRITICAL (a constitution gap counts as CRITICAL), principle X asks an Enhanced plan for a threat and a cost analysis and the plan had neither, now under Threats and cost; U2 MEDIUM, the rollout now also names the runtime image that runs and judging need, as the configuration guide says. Design, spec and tasks unchanged. D1 is fixed by rule, not by an agent decision, and is named in the approval question for a person to confirm
- 2026-12-28 — analyze pass 2, one more: U3 LOW, T002 asked for no enabled key anywhere in the environment files, but int uses that key for public_access; it now means the evaluation object only, as in the quickstart. No choice in it. Tasks checked again against the changed plan
- 2026-12-28 — analyze passed after 3 pass(es) at a137a63; waiting for approval. One pass was asked for; the second and third were needed because pass 1 missed findings
- 2026-12-28 — approval asked as Q3, with the third exception in the delivery check, the deferral of both reviews to issue 273, the agent decision (visual) and the fix of the CRITICAL finding D1
- 2026-12-28 — approved for implementation: Q3 A for the spec, plan and tasks at a137a63, with the exception in the delivery check, the decisions listed under Q3 and the deferral of both reviews to issue 273. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/482#issuecomment-8146189245 as principle XI allows since version 8.1.0; not a personal decision of his. It doesn't cover merging or setting the value
- 2026-12-28 — scope compared before T001 with issue 480, the approval, the design at a137a63 and the full diff: unchanged. main has no new commit; 485 isn't merged yet
- 2026-12-28 — T001 done: the new counter test failed first because the counter had no mark, then all 89 tests of test_evaluation_runs.py passed. The checks passed too; only one wrong assertion in that test was corrected after them
- 2026-12-28 — T002: scope compared with issue 480, the approved design at a137a63 and the full diff, unchanged. The switch, its validation, the three containers, the Blob grant, the setting, the expiry and the third exception of the delivery check are built. Tests were written first and failed for the missing switch. verify_terraform check and ci check pass, 1989 passed and 9 skipped
- 2026-12-28 — scope compared after T003: issue 480, the approved design at a137a63 and the full diff including uncommitted documents agree; no new requirement, interface or impact; no environment file is changed
- 2026-12-28 — T003 done: the documents describe the switch, its expiry and the way back; ci.py check passed with 1989 tests and 9 skipped
