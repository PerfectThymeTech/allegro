---
feature: 602-time-to-answer
issue: 602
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
implement: done
converge: in-progress
converge_passes: 1
converge_gap_passes: 1
updated: 2026-12-30
---

# Gate ledger: 602-time-to-answer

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

- 2026-12-30 — agent decision (visual): one block with a row for each group, limits sentence first — it reads like the present Quality page and fits 320 px
- 2026-12-30 — clarify round 1: 7 question(s) posted
- 2026-12-30 — clarify round 1: 7 answered, 0 deferred
- 2026-12-30 — agent decision Q8: one number for turns without a time — a failed answer sends no event, so a split would be a guess
- 2026-12-30 — agent decision Q9: the line of the Turn-taking judge says Longest wait for a sound — it measures up to the first sound, and own words keep it apart from the new times
- 2026-12-30 — agent decision Q10: kept limits alone never make a run pass — a release still needs a judge that blocks
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze pass 1: 6 findings, 2 MEDIUM and 4 LOW, all settled as agent decisions
- 2026-12-30 — agent decision Q11 (E1, MEDIUM): tests check that the limits exist only where Quality does — FR-020 had no named test
- 2026-12-30 — agent decision Q12 (E2, MEDIUM): tests also cover the call of a single simulated caller and the sentences of a failed run — both change with this feature
- 2026-12-30 — agent decision Q13 (U1, LOW): a time is at most 3,600,000 ms — the event has the same bound
- 2026-12-30 — agent decision Q14 (F1, LOW): a run with a damaged conversation has no values — the plan says so already
- 2026-12-30 — agent decision Q15 (F2, LOW): the plan lists every file that the tasks change — wording only
- 2026-12-30 — agent decision Q16 (D1, LOW): a change of the limits has an audit record and no own log event — the same as for judges
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze pass 2: 2 findings, both LOW, settled as agent decisions
- 2026-12-30 — agent decision Q17 (E3, LOW): a test also covers the sentence of a failed run on the Simulated callers page — it uses the same words as Quality
- 2026-12-30 — agent decision Q18 (F3, LOW): the plan does not list the single run state as changed — it uses the shared view and gets only a test
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-30 — approval question Q19 posted
- 2026-12-30 — approved for implementation by @marvinbuss
- 2026-12-30 — approval Q19 A covers the design at 973f8c63 and all agent decisions: https://github.com/PerfectThymeTech/allegro/pull/612#issuecomment-8216788833
- 2026-12-30 — deferred review: an independent review agent reads the finished code before the image tags for int change, result in issue 273; reviews by people stay due before other access or environments, issue 297
- 2026-12-30 — scope compared before implementation: the issue, the approved design and main are unchanged, the diff has only feature documents
- 2026-12-30 — T001: the branch contains the whole of main with pull request 590, so there was nothing to merge and no conflict. Pull request 608 is not merged, so there is no second definition to compare. Remarks count only when they are sent, which fits FR-002. Prepare, frontend and check passed; a first check failed only because files of the next task were edited while it ran. Scope compared with the approved design: unchanged.
- 2026-12-30 — T002: before the change the three events with a first sound were refused, after it all 38 tests of the file passed. Scope compared with the approved design and the diff: unchanged.
- 2026-12-30 — T003: before the change the field was missing in all new cases of both files, after it all 77 tests passed and the two connection tests passed 10 times while another check used the machine. Scope compared with the approved design and the diff: unchanged.
- 2026-12-30 — T004: scope compared with the issue, the approval and the diff, unchanged. The side of the agents asks for the times, checks each event and gives it its turn. One refinement of the plan: an answer with a handover that follows a remark without a pause is reported only when the caller speaks again, so its time goes to the turn before and not to the current one. The 15 new tests failed before the change because the client had no way to report a wrong time and no time arrived. After it the three files of voice calls passed, 131 tests, and the new tests passed 10 times in a row while another check was running.
- 2026-12-30 — T005 scope reassessed: issue, approved design and diff agree, no new obligation. Every ended call of a run or of a single caller now keeps the times to its answers and its number of turns without one, also when it breaks off or reaches its minute limit. Six tests fail before the change because the fields are missing. All 238 tests of the four named files pass after it, and the new ones passed ten times in a row.
- 2026-12-30 — T006 scope reassessed: issue, approved design and diff agree, no new obligation. A scored Quality run keeps the values of both groups once, by nearest rank and from 10 answers on. If a finished call of the run was made before the times were kept, the whole run counts as not measured, so no value rests on a part of the calls. Before the change the figures have no such block. The 129 tests of the four management files pass after it.
- 2026-12-30 — T007 scope compared: issue 602, the approved design at its approval and the full diff including uncommitted changes agree. No new impact. The words of the block live in the new files state/answer_times.py and components/answer_times.py. The tried call in Last conversation also shows both times, because FR-003 covers each spoken conversation. The link to the slowest conversation is a line of text with an Open conversation button, because button labels do not wrap at 320 px.
- 2026-12-30 — T007 evidence: against the commit of T006 the two changed unit test files stop because the module with the words of the block is missing; code and tests were written together, so this was checked afterwards. With the change 76 unit tests, the 5 new browser tests and the 3 Quality browser tests pass. The keyboard test ran 12 more times, three processes at once beside the linters and unit tests, without a failure.
- 2026-12-30 — T008 scope compared: issue 602, the approved design and the full diff including uncommitted changes agree. No new impact. The case without storage for evaluation is proven by the present test of the live composition in test_live_composition.py: without it the whole service that keeps the limits does not exist.
- 2026-12-30 — T008 evidence: before the change the new tests stop because the module with the limits is missing. Then they found that content which is no form crashed instead of being refused, which is fixed. With the change test_answer_limits.py and test_evaluation.py pass with 84 tests, and the linters and the type check find nothing.
- 2026-12-30 — paused after T008: session time budget
- 2026-12-30 — resumed: T009, after the quick check on the merge of main
- 2026-12-30 — Scope compared before T009: issue 602, the approved design at 973f8c63 and the diff are unchanged in scope. T009 keeps every approved obligation and adds no impact.
- 2026-12-30 — T009: the new cases failed first because the run had no limits and because a start without readable limits was accepted. Afterwards both named files passed. The model also refuses limits on a run without calls. A start that is refused as unavailable keeps the copy of a draft until it expires, as for every other failed read.
- 2026-12-30 — quick check on the merge of main at ea4f2544 passed: 1720 tests, all lint, type, Terraform and secret checks. Its first run in this session had stopped at the Terraform step only because this new environment had no providers yet
- 2026-12-30 — quick check on T009 at ce118f28 passed, then T009 was pushed
- 2026-12-30 — scope before and after T010 compared with issue 602, the approved spec, plan and data model and the whole diff: unchanged. The verdict follows Design 6 and FR-016 and FR-017
- 2026-12-30 — T010 evidence: before the change the gate test failed for the named reason, a run that misses a blocking limit passed or had no verdict instead of failed. After it the four unit files and the gate file pass: 324 tests, 2 skipped. A summary that was read before the figures were stored is judged again, and a run in which no conversation counts shows no 0 of 0. mypy and ruff are clean
- 2026-12-30 — T010 quick check passed in a prepared copy of the commit: 1720 tests and all static checks
- 2026-12-30 — scope before and after T011 compared with issue 602, the approved spec, plan and data model and the whole diff: unchanged. The unit tests of the form are in a new file, tests/unit/test_answer_limits_state.py, in addition to the two named files
- 2026-12-30 — T011 evidence: before the change 14 unit tests failed for the named reason, the page had no sentence. The browser test then found that the focus never reached the field with a mistake, which is fixed in the form. The new browser tests passed 12 of 12 times while other tests were running, and the three browser files and two unit files passed after that: 172 tests. mypy and ruff are clean
- 2026-12-30 — T011 quick check passed at 029e8167: 1720 tests and all static checks
- 2026-12-30 — scope before and after T012 compared with issue 602, the approved spec, plan and data model and the whole diff: unchanged. The words are in state/answer_times.py and components/answer_times.py, where the rest of the block is
- 2026-12-30 — T012 evidence: before the change the unit file could not import the comparison and the two integration cases failed because an overview had no earlier run. After it the browser file and the integration file pass with 97 tests, and the two unit files with 104. mypy and ruff are clean
- 2026-12-30 — T012 quick check passed at 992d13ae: 1720 tests and all static checks
- 2026-12-30 — paused after T012: session time budget
- 2026-12-30 — resumed: T013, after the comment 8219360444 of @marvinbuss
- 2026-12-30 — main merged with 615, which only changes the image tags of int. 608 is still an open draft, so there is no merged definition of the time to compare with FR-001. Scope compared with issue 602, the approved spec, plan, data model and the whole diff: unchanged
- 2026-12-30 — T013 quickstart, automated part, on the final code: quick check passed with 1720 tests and 12 skipped, runtime times 77, values and verdict 114, calls and limits 66, page in the browser 9, end-to-end suite passed. The int part comes with the deployment
- 2026-12-30 — T013 comparison with every requirement found one fault: a slow read of the limits after a return to Quality could replace limits saved meanwhile. The test failed first, then passed after the fix (FR-013, FR-020)
- 2026-12-30 — T013 end-to-end: the simulated caller test now also asserts the answer time that the real runtime sends and the real console stores. It passed 12 more runs under load
- 2026-12-30 — Independent review of 950c28ca by an agent, comment 8219645694: acceptable for int with conditions, nothing critical or high. M1 the last time of a call was lost when the connection refuses a second reader: the double now refuses it, the test failed, then passed after the console waits for its cancelled tasks
- 2026-12-30 — Review M2 and M3: the runbook for evaluation names what to do before going back to an older image with its three effects, and how to repair a damaged record of the limits in place
- 2026-12-30 — Review L1: Releases now says that limits for the time to the answer were not checked; tests failed first, then passed. It changes no verdict and follows the approved answer to Q3 and FR-017. L2: the too short time before a first handover is named in the page description and the runbook. L3: a time that comes during an interruption stays with the turn before; the test failed first, then passed
- 2026-12-30 — T013 screenshots of the block and the form at 1440 and 320 px in light and dark are attached to the pull request comment. Scope compared again with the issue, the approved design and the whole diff: unchanged, no gate reopened
- 2026-12-30 — implementation complete: all 13 tasks are done
- 2026-12-30 — converge pass 1 started as a full comparison. Scope compared with issue 602, the comments, the approved design and the whole diff against main, including the review fixes: unchanged
- 2026-12-30 — converge pass 1, full, compared all 78 keys at ead5db85 with main at c5509773: one gap, next is repair. FR-013, medium: after a new visit to Quality, a late answer of a save can replace newer limits that were read meanwhile, and a late read of newer limits is dropped after an older save. The server still refuses a save that is based on them. Scope and design are unchanged. Appended T014
- 2026-12-30 — T014: the new test failed for both orders of the answers, because the page showed the older limits, and passes with the fix, 14 passed in its file
- 2026-12-30 — T014 checks on the final code: quick check passed with all static checks and 1720 tooling tests, end-to-end suite 27, runtime times 77, values, verdict, calls, limits and gate 280, page in the browser 9, further management tests of this feature 339. The quick check runs no management tests, so these ran separately
