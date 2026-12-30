---
feature: 604-say-ai-once
issue: 604
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 4
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 604-say-ai-once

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

- 2026-12-30 — agent decision (visual): one more text setting in Channels in the existing style, no mockup, because the page already has this kind of setting
- 2026-12-30 — clarify round 1: 5 question(s) posted
- 2026-12-30 — resumed: clarify round 1. Scope compared with issue 604, the answers and main after 590: same outcome and same impacts, no new obligation
- 2026-12-30 — clarify round 1: 5 answered, 0 deferred (marvinbuss, comment 8216325708). The reply names no presentation ID, so the reconciliation tool cannot match it. P604C1 is the only list ever posted, the reply came after it and answers every question by its number
- 2026-12-30 — agent decision Q6: Channels refuses own words that do not say it, and the runtime then uses the default words — otherwise such words would switch it off
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — the word check and the first answer were tried in a scratch script outside the repository; no code changed
- 2026-12-30 — plan written: one greeting request as today, a local check, a fixed line for honest answers and one optional setting with schema 2.4.0
- 2026-12-30 — eight tasks written, tests first in each
- 2026-12-30 — analyze pass 1: seven findings, three MEDIUM and four LOW, all settled as agent decisions; plan, contract, tasks and quickstart changed, tasks written again to match
- 2026-12-30 — agent decision Q7 (F1, MEDIUM): task T005 also updates and runs the existing tests of the composed instructions — otherwise its push would fail
- 2026-12-30 — agent decision Q8 (F2, MEDIUM): the word check uses word stems, and the error message suggests chatbot or AI with a word for assistant — otherwise honest words in other languages could be refused without a way out
- 2026-12-30 — agent decision Q9 (F3, MEDIUM): in text, words before a tool call or handover say it and count as said, in voice only the complete answer counts — these are the words that people get
- 2026-12-30 — agent decision Q10 (F4 to F7, LOW): the tasks name the sequence diagrams, simulated calls and a conversation with own words, and the known limit covers voice and text — gaps in coverage and wording
- 2026-12-30 — analyze pass 2: two findings, one MEDIUM and one LOW, both settled as agent decisions; the open pull requests 594 and 608 don't use the schema version of this plan
- 2026-12-30 — agent decision Q11 (F8, MEDIUM): tasks T003 to T006 run all backend tests and the end-to-end tests, and may change only expected texts in existing tests — more tests compare these texts than the tasks named
- 2026-12-30 — agent decision Q12 (F9, LOW): the data model counts words that went out earlier in the same text request as said — it now matches the plan
- 2026-12-30 — analyze pass 3: one MEDIUM finding, caused by the fix of pass 2; a trial run of all backend tests here was stopped after 500 seconds at 29 percent, while the end-to-end tests passed in 38 seconds
- 2026-12-30 — agent decision Q13 (F10, MEDIUM), replaces Q11: tasks T003 to T006 run the affected backend tests and the end-to-end tests, Project checks runs the complete suite, and existing tests may change only in expected texts — all backend tests take too long for a check after each task
- 2026-12-30 — analyze passed after 4 pass(es); waiting for approval
- 2026-12-30 — approval question Q14 posted for design commit 3a941980
- 2026-12-30 — approved for implementation by @marvinbuss: design commit 3a941980 with the agent decisions of Q14 (comment 8217112904)
- 2026-12-30 — scope compared with issue 604, the approval and main: same outcome and same impacts. Notes of the approval: take over the version of pull request 594 of live_instructions, and in voice the half sentence and the first sentence of an answer are one spoken piece, which the approved design already gives because the voice gets the complete answer
- 2026-12-30 — T001: main has nothing new since the plan, and pull requests 594 and 608 are still open, so the plan fits as it is. Prepare and check pass. Scope compared with the approved design: unchanged.
- 2026-12-30 — T002: the new module and its tests, 118 pass. Refinements within the design: a question after a short salutation gets the words between them, known abbreviations such as St. do not end a sentence, a first sentence under 25 characters is checked together with the next one, missing words are joined to a first answer with a dash so that both stay one spoken piece, and own words get no speaker phrase if they already have one or are in another language. The strict check refuses a module that nothing imports, so T002 and T003 were checked and pushed together as two commits.
- 2026-12-30 — T003: the greeting in voice and text says it once, with one model request. Affected backend tests, the quick check and the end-to-end tests pass; the voice tests ran in one of their five store variants, Project checks runs all. A long greeting showed that short words such as way were taken for abbreviations; fixed with a list of abbreviations. Scope compared with the approved design: unchanged.
- 2026-12-30 — T004 is not finished and stays open: the code, the documentation and most of its tests are in place. A first answer without a greeting says it once in voice and text, and an answer that the caller never heard does not count as said. Affected backend tests pass in one of five store variants; the quick check, the end-to-end tests and the rest of the backend tests have not run on this state. Still to write: tests for a skipped and a late greeting, a wait remark and a question back. Scope compared with the approved design: unchanged.
- 2026-12-30 — paused after T003, with T004 in progress: session time budget
- 2026-12-30 — resumed: T004. Issue 604, the approved design and the whole diff compared: scope unchanged. The maintainer asked to go on with T004 to T008 on the present version of the voice instructions.
- 2026-12-30 — correction of the entry for T003: it says that the end-to-end tests pass. That was wrong. Their test still expected the old greeting until now, so they cannot have passed on that code, and CI was cancelled before its end-to-end job for both pushes with product code. The expected greeting is updated together with T004.
- 2026-12-30 — T004: a first answer without a greeting says it once in voice and text; the missing cases for a skipped, late or interrupted greeting, a wait remark, a question back and words before a tool call are tested. The end-to-end tests pass, 27 of 27. Of the affected backend tests with all store variants, 1357 passed and one in test_content_privacy.py failed, because its greeting fails and it still expected the first answer without the half sentence. Only its expected text changed; that file then passed, and the test passed ten times alone. The rest was not repeated, because no product code changed after it. The quick check passed before the last two edits of tests; formatter and linter passed after them.
- 2026-12-30 — T004 also fixes an error of its own: the request for the half sentence counted towards the size limit, so a version exactly at the limit would load but fail at its first answer. Not run: test_record_capacity.py, which Project checks runs. Scope compared with the approved design: unchanged.
- 2026-12-30 — T005: the fixed lines for honest answers are in the platform rules of every agent and at the end of the voice instructions; the default voice instructions are unchanged. The new tests failed first because the line was missing. The quick check passed (1720 passed, 12 skipped), the end-to-end tests passed (27 of 27), and so did the affected backend and management tests. The backend tests ran in one of five store variants; Project checks runs the others and test_record_capacity.py. Scope compared with the approved design: unchanged.
- 2026-12-30 — T006 is not finished and stays open: the code, the tests and the documentation of the own words are in place, with schema 2.4.0 in both applications. The new voice test found that a first answer in a call used the default words in place of the own ones; that is fixed. The named management tests pass (323), and so do the backend tests about own words and schema versions, in one of five store variants; the new voice test for a first answer passed ten times. Not run on this state: the quick check, the end-to-end tests and the rest of the affected backend tests. Scope compared with the approved design: unchanged.
- 2026-12-30 — paused after T005, with T006 in progress: session time budget
- 2026-12-30 — resumed: open checks of T006, then T007, T008 and the converge pass. Issue 604, the approved design and the whole diff compared: scope unchanged. Pull request 594 is not merged, and main has nothing that this work needs.
- 2026-12-30 — T006 complete: the quick check passed with 1720 tests, 12 skipped. All 27 end-to-end tests passed on the T006 state. The 929 affected backend tests passed with one of the five store variants, and Project checks runs all of them. The scope is unchanged. The quick check overlapped with the first edits for T007 in management, so it runs again with T007.
- 2026-12-30 — T007 complete: Channels and the older settings page have the section Introduction with the default words, their state, both fixed sentences and the refusal at the field. The 120 unit and browser tests of the task and of the command palette passed, the new browser tests passed ten more times in separate runs, and the quick check passed with 1720 tests, 12 skipped. Screenshots showed that the menu entry broke in the middle of the word next to its label Changed; the menu now keeps words whole, also at 320 px. The error message stands directly under the field, where every other text field has it, and not at the end of the section. Issue, approved design and whole diff compared: scope unchanged.
- 2026-12-30 — T008 complete: a new end-to-end test takes own words through both real applications into a text greeting, a voice greeting and the fixed line of the voice, refuses unclear words, and gets the default words back after a restore. It failed as it should when the text or the voice ignored the own words. The helper for voice tests sent the same request ID each time, which management refuses on purpose; each voice test now has its own. All 28 end-to-end tests passed, and the quick check passed with 1720 tests, 12 skipped. Quickstart steps 1, 2, 4, 5 and 6 passed on this state. Step 3, the voice tests, passed with T006 on the same backend code; the repeat of today had reached test 395 of 429 without a result yet. The steps by hand in Channels were not done by hand: the browser tests and the new end-to-end test cover them. No default text and no line of modality_defaults changed. Project checks for the pushed head is pending, as marvinbuss asked, and is recorded with converge. Main is two commits ahead without pull request 594 and without a conflict, so it was not merged.
- 2026-12-30 — implementation complete: all eight tasks are done. Issue 604, the approved design and the whole diff compared: scope unchanged
