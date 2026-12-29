---
feature: 155-turn-taking-check
issue: 155
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-29
---

# Gate ledger: 155-turn-taking-check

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

- 2026-12-29 — agent decision (visual): one more choice and row on the Judges page, limits above the switch and the gate, slowest answer below the sentence — matches the mock-up and the existing components
- 2026-12-29 — clarify round 1: 4 question(s) posted
- 2026-12-29 — clarify round 1: 4 answered, 0 deferred. Q1 to Q4: A, from https://github.com/PerfectThymeTech/allegro/pull/534#issuecomment-8172703642, decided by Copilot in the maintainer's local Allegro Project under the standing instruction in issue 176 (issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0, and not as a personal decision of his. The reconciliation script settled all four
- 2026-12-29 — scope compared on resume with issue 155, the answers above and the diff (documents only): the answers add one optional stored field to a part of a call, and the slowest answer is calculated instead of stored. sdd-scope is updated, the track stays high-risk
- 2026-12-29 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-29 — plan and tasks done: four tasks, one judge type and one optional stored field
- 2026-12-29 — analyze pass 1 at commit:0eb8c74650dbb4dcd8cdec244822a361df6b38d8: the implementing agent read the spec, plan, data model, contract, quickstart and tasks against each other, the constitution and the code. All 18 requirements have a task and a check, the size is within the limits. 0 findings. While the design was written, three details were corrected before this pass: an older image reads the Judges page again after the judges are archived, the form of a time in the contract, and an upper number of stretches
- 2026-12-29 — analyze passed after 1 pass(es)
- 2026-12-29 — approval for implementation of the design at commit:0eb8c74650dbb4dcd8cdec244822a361df6b38d8, given in advance with the answers of P155-1 (https://github.com/PerfectThymeTech/allegro/pull/534#issuecomment-8172703642). Its conditions are met: four tasks, one judge type, one optional stored field, and no new setting, route, container or model call. The new reason for an older call is one more value of an existing field. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0, and not as a personal decision of his. It confirms the visual agent decision and the agent decisions about details in the plan. It doesn't cover merging
- 2026-12-29 — scope compared with issue 155, the approved design and the full diff before T001: unchanged, no application code yet. main has nothing new
- 2026-12-29 — T001 done: judge type, optional stretches of a message, cause for a call without times, and the rules without a model. The tests were written first and failed. The five test files of the task: 186 passed. ci.py check passed (1595 tests, 12 skipped). No later task is affected and main has nothing new
- 2026-12-29 — scope check before T002: issue, answers of round 1, approved spec, plan and tasks and the diff agree; same scope, no reset
- 2026-12-29 — T002 done: tests failed first, then test_judges_state, test_judges and the switch tests of test_controls gave 76 passed; ci.py check passed with 1595 passed and 12 skipped. Seen at 320 and 1440 px in light and dark. The shared switch keeps On and Off on one line, because the long name broke it at 320 px
- 2026-12-29 — scope compared before T004 with issue 155, the approved design and the diff, after merging main with 529: unchanged, no reset. T004 came before T003 because it only waits for 529
- 2026-12-29 — T004 done: slowest answer in the dialog of a conversation, architecture, console guide and runbook. The code came before the test this time; with the value switched off both cases of the new test fail, with it they pass. test_judging 44 passed, browser test_quality 3 passed, ci.py check passed with 1595 passed and 12 skipped. Nobody has looked at a picture of the new line yet
- 2026-12-29 — paused after T004: T003 waits until 530 is merged to main, and the session time budget is nearly used up. Left: T003, a look at the dialog, converge and ci.py quick
- 2026-12-29 — resumed for T003 after main with 530 (a8ef4706) was merged, started by https://github.com/PerfectThymeTech/allegro/pull/534#issuecomment-8174365147. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction in issue 176, and not as a personal decision of his. No new approval is needed. Scope compared with issue 155, the answers of round 1, the approved design and the full diff: unchanged, no reset. 530 changes when the last parts of a call are stored, not their times, so the planned measuring fits. 532 isn't on main yet
- 2026-12-29 — T003 done: a call keeps when each side was heard and how many words of its part came before, measured where the parts are cut and stored with the part. Only times and numbers, no words again and no sound. The new tests failed first, among them the call of a run that was not applicable. The four test files of the task: 162 passed. With test_evaluation_runs, test_judging and test_turn_taking: 315 passed. ci.py check passed with 1595 passed and 12 skipped. The log, trace and audit test was tried with a leak of a spoken word and of the instructions and failed both times. Scope compared again with issue 155 and the approved design: unchanged
- 2026-12-29 — looked at the new line in the dialog at 1440 px in light and 320 px in dark: Slowest answer 5.4 s stands under the sentence, muted, on one line, without overflow. The stand-in of the browser tests shows it for every judge of a call; the real code only for this one, which test_judging proves
- 2026-12-29 — implementation complete. main with 536 and 537 merged at de56db8a; 532 isn't on main, so the small function for the wait stays
- 2026-12-29 — scope compared before converge pass 1 with issue 155, the answers of round 1, the design approved at 0eb8c746 and the full diff to main at a007c6bc: unchanged, no reset
