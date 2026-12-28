---
feature: 172-quality-new-failures
issue: 172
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
implement: done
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
- 2026-12-28 — resumed with the answer to Q1; scope compared: issue unchanged, branch holds only this feature's artifacts, main at fb88d14 without #471; the answer adds the choice of the target to the page, which is recorded in the spec with the same impacts
- 2026-12-28 — clarify round 1: 1 answered, 0 deferred; Q1 is A, decided by Copilot in the maintainer's local Allegro Project under his standing instruction (issue 176, comment 8077649685) and posted by his account in pull request 475, comment 8137325301; Principle XI 8.1.0 counts it, and it isn't a personal decision of his
- 2026-12-28 — agent decision Q2: the sentence about the comparison shows only when a conversation failed, because it belongs to the list of failures
- 2026-12-28 — agent decision Q3: while a run goes on there is no choice, as in the dialog of Run this case
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created: standard, no contract and no diagram; written against main at fb88d14 and pull request 471 at 0b70d1e
- 2026-12-28 — tasks created: 4 tasks in 4 phases, within the size limits
- 2026-12-28 — analyze pass 1: 3 findings, none CRITICAL or HIGH (A1 MEDIUM, A2 LOW, A3 LOW); size within the limits
- 2026-12-28 — agent decision Q4 (A1, MEDIUM): failures get their label as soon as the list shows them, also while the draft is still being scored; the live numbers wait until the draft has its own, because the list shows these failures today
- 2026-12-28 — agent decision Q5 (A2, LOW): the page keeps only what the comparison needs of the live run and none of the judges' reasons, because the comparison never uses them
- 2026-12-28 — agent decision Q6 (A3, LOW): the live run is read beside the numbers of the next run, with its own limit of 5 seconds, so that a slow live run can't fail the page
- 2026-12-28 — reopened clarify and the later gates: Q4 adds an edge case to spec.md, and the plan and tasks follow it
- 2026-12-28 — clarify passed again; fresh scan after Q4 found no remaining questions
- 2026-12-28 — plan updated for Q4 to Q6; constitution check unchanged
- 2026-12-28 — tasks updated for Q4 to Q6; still 4 tasks
- 2026-12-28 — analyze pass 2: 0 findings; all requirements covered, 4 tasks, size within the limits
- 2026-12-28 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-28 — asked Q7 for implementation approval of the design at 63be0b5
- 2026-12-28 — approved for implementation: Q7 A for the spec, plan and tasks at 63be0b5, with the agent decisions on the look and Q2 to Q6. Decided by Copilot in the maintainer's local Allegro Project under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/475#issuecomment-8137753992 as principle XI allows since version 8.1.0; not a personal decision of his. This doesn't cover merging or switching anything on
- 2026-12-28 — merged main at 1a81fb8, which has 471; T001 scope: issue, approval 8137753992, approved design at 63be0b5 and full diff compared; unchanged, all evidence items kept
- 2026-12-28 — T001 done: comparison on the server; tests written first and seen failing; 279 targeted tests passed, 1 skipped; ci.py check passed
- 2026-12-28 — T002 scope: issue, approval 8137753992, approved design at 63be0b5 and full diff compared; unchanged, all evidence items kept
- 2026-12-28 — T002 done: control moved unchanged first with the single run tests green (27 unit, 9 browser), then the choice on the Quality page; tests failed before the code, now unit, integration and browser files of the task pass and ci.py check passes
- 2026-12-28 — T003 scope: issue, approval 8137753992, approved design at 63be0b5 and full diff compared; unchanged, all evidence items kept
- 2026-12-28 — T003 done: labels, order, live numbers, the sentence and the origin of a conversation; following the link now also closes the dialog; 84 unit, integration and Quality browser tests, 18 other browser tests and the full check passed
- 2026-12-28 — T004 scope: issue, approval 8137753992, approved design at 63be0b5 and full diff compared; unchanged, all evidence items kept
- 2026-12-28 — T004 done: docs for the page, the comparison and the tests; no environment sets the evaluation storage, infra and workflows are untouched, main has no newer commit; quickstart tests 247 plus 11 in the browser and the full check passed; a failure without a named judge now counts as not compared
- 2026-12-28 — implementation complete
