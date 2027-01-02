---
feature: 736-conversation-summary
issue: 736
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
converge: converged
converge_passes: 2
converge_gap_passes: 1
updated: 2027-01-02
---

# Gate ledger: 736-conversation-summary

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

- 2027-01-02 — agent decision (visual): one more column and one card in the existing page, no new page or control, and one diagram in the documentation — the issue names exactly these two places
- 2027-01-02 — clarify round 1: 6 question(s) posted
- 2027-01-02 — resumed: answers to clarify round 1; the issue and the spec are unchanged since round 1 and the branch has only documents, so the scope comparison found no new impact beyond the answers
- 2027-01-02 — clarify round 1: 6 answered, 0 deferred
- 2027-01-02 — agent decision Q7: the reason has at most 60 characters and every other text at most 160 — one short line on the page and a fixed upper size in the record
- 2027-01-02 — agent decision Q8: a summary that is being written stops when a judge needs its place and is not asked again — this is what judges go first means with one request for each end
- 2027-01-02 — agent decision Q9: a number with separators is one group of digits — the form of a phone or card number is hidden too
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — agent decision Q10: a text with nothing but replaced digits makes the answer unusable — it says nothing
- 2027-01-02 — agent decision Q11: a conversation has content if the person wrote or said something recognized — a greeting alone says nothing about the person
- 2027-01-02 — clarify rechecked: Q10 and Q11 only name what the edge cases already said, the two assumptions point to the plan, no requirement changed and a fresh scan found no question
- 2027-01-02 — disabled increment exception (constitution X), to be confirmed with the approval. Rationale: one setting, off in every environment before the merge, and reversible. Planned proof: tests that nothing is asked or written while it is off and that no environment switches it on. Deferred: the reviews of security and privacy by the affected owner, due before anybody else, real callers or another environment use it. Owner: marvinbuss; activation issue 297. Not deferred: the privacy review of this design before the approval, the one of the code before the activation, and the pull request reviews
- 2027-01-02 — plan created or updated
- 2027-01-02 — plan corrected: the environment check needs the new setting, and version 1.4.0 of the record contract is part of the design, because a contract test compares the published copy with it
- 2027-01-02 — tasks created or updated
- 2027-01-02 — independent privacy review of the design at 8aa8eccc by a separate review agent: OK after changes, four MEDIUM and two LOW findings P1 to P6, none critical or high; not applied yet, the follow-up is offered to the maintainer
- 2027-01-02 — analyze pass 1 at db587832: 8 findings posted as one question (round 1, P736A1), which replaces the answered clarify round 1 kept at 25cd9c1b
- 2027-01-02 — resumed: answer to analyze round 1, P736A1. Q12: A by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/751 (comment 8306319256), given on the design at db587832: all eight findings as described, without a judge stopping a running summary, without the second try, and with a limit of 650 new lines of product code; above it, stop and ask
- 2027-01-02 — scope comparison: the issue is unchanged and the branch has only documents. The answer changes the spec (what is promised about personal data, stored summaries while the setting is off, the note on the card, the log entry, judges), so clarify and every later gate are open again. No evidence item is dropped
- 2027-01-02 — the agent decision Q8 is replaced by the answer of marvinbuss in comment 8306319256: a running summary is not stopped, and a judge or a simulated caller without a free place waits and tries again, as today
- 2027-01-02 — checked in the code: quality runs and their simulated callers try again when the runtime is full, but an editor who tries a judge or writes a caller by hand is told at once to try again. This is today's behavior, and a running summary can now cause it for a few seconds; named in the plan and for the approval
- 2027-01-02 — Q12 integrated: all eight findings, the two parts left out and the limit of 650 lines are in the spec, plan, tasks and supporting documents. The second review counts names only after the switch, because no model writes a summary before
- 2027-01-02 — second look of the same review agent at 39fe4391: OK after changes, P1 to P6 resolved, nothing critical or high, two MEDIUM and four LOW points N1 to N6, which marvinbuss asked the agent to settle in comment 8306319256
- 2027-01-02 — agent decision Q13 (N1, MEDIUM): three texts in the Test Lab say that editors can see a short summary for 30 days if summaries are on, and the sentence on Conversations changes only for editors — the old texts would be untrue, and the page of a tester stays as it is
- 2027-01-02 — agent decision Q14 (N2, MEDIUM): about 20 made-up conversations after the switch, no others in int until the count is recorded, one hit switches off, and marvinbuss accepts the monitoring status first — the count needs enough cases and a consequence
- 2027-01-02 — agent decision Q15 (N3 to N6, LOW): invisible characters drop the summary, three tests are added, the times of console, backups and logs are named, a bad summary is removed before switching on again, and a chosen test recording is named as separate — small corrections without a new part
- 2027-01-02 — clarify rechecked after Q12 to Q15: a fresh full scan found no question
- 2027-01-02 — plan and tasks updated for Q12 to Q15; estimate 603 of 650 new lines of product code
- 2027-01-02 — analyze passed after 2 pass(es); waiting for approval
- 2027-01-02 — approval of the design at 39f3181a asked as Q16, which replaces the answered analyze round 1 kept at 354eded
- 2027-01-02 — resumed: answer to the approval question Q16 by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/751 (comment 8306652378), given on the design at 39f3181a: approved, with one change to Q14 and a limit of 700 new lines of product code; above it, stop and ask
- 2027-01-02 — scope comparison: the issue is unchanged and the branch has only documents. The change concerns FR-014 and the limit, so the gates are checked again. No impact is added or dropped and every evidence item stays due
- 2027-01-02 — the agent decision Q14 is replaced by the answer of marvinbuss in comment 8306652378, prompted at 39f3181a: about 20 conversations are checked after the switch while others go on, a hit switches nothing off, the number of hits goes into issue 297 and decides what must be better before real callers, and whether the model service may keep flagged text is a point of issue 297 due before real callers
- 2027-01-02 — clarify rechecked after the change to Q14: a fresh full scan found no question
- 2027-01-02 — plan, quickstart and tasks follow the change; the estimate stays at 603, now of 700 new lines of product code
- 2027-01-02 — analyze passed after 3 pass(es) at b04a2b95: no finding, 12 tasks in 4 stories, no limit of the review size exceeded; the approval was given with exactly this change, so it is not asked again
- 2027-01-02 — approved for implementation by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/751 (comment 8306652378): the design at 39f3181a with the change to Q14 and the limit of 700 lines, as applied in b04a2b95. The approval also confirms the agent decisions Q7, Q9, Q10, Q11, Q13, Q15 and the visual one, and the disabled increment exception
- 2027-01-02 — scope before T001: compared the issue, the approved design and the whole diff; unchanged, only the change approved in the reply to Q14 and the limit of 700 lines are new
- 2027-01-02 — T001: the tests failed first because the module did not exist, then all passed; 195 new lines of product code. The quick check reports the new module as unreachable until T002 imports it, so it runs with T002 and both are pushed together
- 2027-01-02 — T002: scope compared before the task, unchanged. Eight tests failed first because the record had no such field, then all 284 named tests passed. A summary keeps the expiry of its record, also after the waiting time of a text conversation. The quick check ran while files were edited, so it is repeated with T003
- 2027-01-02 — T003: scope unchanged against the issue and the approved design. The new tests failed first because the reads had no switch for summaries, then 51 tests of the runtime and 107 of the console passed. The quick check passed for T001 to T003. 235 new lines of product code so far, limit 700
- 2027-01-02 — T004: scope compared with the issue, the approved design and the diff, unchanged. The new tests failed first because there was no way to ask for a summary. Now the judging tests pass, ten runs in a row, as do the judge, caller voice and written caller tests and the quick check. 280 new lines of product code of 700 so far.
- 2027-01-02 — T005: scope compared with the issue, the approved design and the diff, unchanged. The new tests failed first because the setting was unknown. Then 206 backend tests, 248 tools tests, the Terraform checks and the quick check passed. 306 of 700 new product lines
- 2027-01-02 — before T006: issue, approved design and full diff compared, scope unchanged
- 2027-01-02 — T006: a text conversation gets its summary after the end. The tests failed first because the module did not exist. The named check passes with 356 tests, the two files that depend on time passed ten times beside other tests, and the quick check passes. 490 new lines of product code so far.
- 2027-01-02 — scope before T007: the issue, the approved design and the diff agree, and the scope is unchanged
- 2027-01-02 — paused after T006: session time budget. T007 is unfinished and not ticked: its code and tests are in and the new tests passed once, but the full named check, ten repeats of the time-dependent tests and the quick check are open. Main was merged because it conflicted; the output limit of the prompt review now passes through the counted request, and one test double got the usage field.
- 2027-01-02 — resumed: T007. The maintainer asked to go on with T007 to T012 and to add one row for the summary to the page on stored data once pull request 760 is on main; that is documentation of the approved behavior, so scope and gates are unchanged. Compared the issue, the approved design and the full diff: no new requirement or impact.
- 2027-01-02 — T007 done: the scope is unchanged. The named check passes with 651 tests, the new voice tests pass ten times in a row, also beside other tests, and the quick check passes. Product code stands at 518 of 700 new lines
- 2027-01-02 — T008 done, scope unchanged. T008 to T010 were built and tested together on one frontend build: 457 unit and contract tests and 123 browser tests pass. The card was looked at in light, with focus and at 320 px
- 2027-01-02 — T009 done, scope unchanged. Tested together with T008; only an editor sees the column
- 2027-01-02 — T010 done, scope unchanged. Tested together with T008
- 2027-01-02 — T011 done, scope unchanged. Eight tests pass ten times in a row. With a temporary change that let a summary wait in the queue of the judges, the two cases with a hanging model failed, so the test proves the rule
- 2027-01-02 — T012: the scope is unchanged. Two sentences in the security page and one in the code of the console were outdated and are corrected. New lines of product code, plan then real: total 603 and 687, limit 700. Runtime 445 and 504: summary 142 and 195, conversation summary 137 and 134, judging 31 and 30, composition 29 and 28, model adapter 17 and 21, record writer 15 and 7, conversation 15 and 16, text conversation 11 and 11, reading 22 and 22, settings with observability, live and voice 15 and 22, record repository with records 11 and 18. Console 147 and 169: state 31 and 27, record client 28 and 25, panel 36 and 48, page 26 and 32, timeline 21 and 28, export 1 and 1, test lab 4 and 8. Terraform with the environment check 11 and 14
- 2027-01-02 — T012: a new test in code e2e runs both real applications, the record store of the runtime and the client of the console, for a summary that is asked for, not asked for, and switched off. Three cases pass. Main has no page on stored data yet, so its row for the summary is open until pull request 760 is merged
- 2027-01-02 — checks after T012 on commit 3eefce23: the quick check and the documentation check with 179 diagrams passed, and the focus test of the details panel passed ten times in a row; two earlier runs of the quick check failed only because files were changed or committed while they ran
- 2027-01-02 — the page subtitle Content-safe by default stays, because summaries are off by default and it does not say that records never hold content
- 2027-01-02 — implementation complete
- 2027-01-02 — paused in converge after pass 0: session time budget; docs/stored-data.md is not on main yet, so its row for the summary is still open
- 2027-01-02 — resumed converge: the maintainer left the row in docs/stored-data.md out of this pull request, it follows in a change of its own. Issue, approved design and product code are unchanged
- 2027-01-02 — merged main with feature 720, because docs/security.md was in conflict: both rows of this feature stay and the new row of main is added. The runtime and the console files of this feature are unchanged by it
- 2027-01-02 — converge pass 1 compared the product code of commit 1c23f570 with the design and broke 24 statements of it one at a time. The code matches the design, scope is unchanged. Three statements had no test that fails: a judge who takes the last place during the capacity read (FR-009), the waiting time before the 30 seconds and the guessed end after a restart (FR-001), a role lost before a later page of the list (FR-007). Next: repair with T013 to T015, tests only
- 2027-01-02 — T013 to T015 done: each of the four new tests failed when its statement was broken once and passes on the unchanged product code; the two runtime files passed ten times in a row and the quick check passed
- 2027-01-02 — implementation complete
- 2027-01-02 — converge pass 2 begun on commit 53c5f57f, product code unchanged since T012. Passed there: 849 runtime tests of this feature, 52 voice tests of the summary, 458 console tests; the quick check passed on the same content before the commits. The two voice files hold 626 tests and were not run completely here; ten of them take as long as on main, so the feature does not slow the shutdown. Still to run after the merge of main: the end-to-end tests, the documentation check and the browser tests of this feature
- 2027-01-02 — paused in converge after pass 1: session time budget; pass 2 is not recorded yet
- 2027-01-02 — three findings of the independent privacy review of the built code are fixed, without a change of the design: a call whose record was lost no longer keeps its words until the next conversation starts (new test_a_call_whose_record_is_lost_keeps_no_words, which fails on the old code), eight more invisible characters drop a summary, and the note of voice tests in Test Lab names the short summary like the note of text tests. 353 runtime tests of the summary and 218 console tests pass
- 2027-01-02 — final-reassessment {"type":"full","changes":"Pass 2 compared code commit f0084c57 with issue 736, the approved design and the full diff with main. Since pass 1 the product code changed only by the three fixes of the maintainer from the independent privacy review of the built code: the words of a call whose record is lost are forgotten right after the end and a text keeps no copy, eight more invisible characters drop a summary, and the note of voice tests names the summary. They bring the code closer to the plan and change no scope. docs/security.md says at most 30 seconds after the end for the words of a call, which fits. Each fix was broken once: the lost record and the invisible characters were noticed, except one character that normalization already turns into a blocked one; the copy of a text and the voice note had no test that fails, so two tests were added, without product code. No gap is left. Main had nothing new to merge. Run on this commit: the repository check with 1722 passed and 12 skipped, 36 end-to-end cases with both apps, the documentation check with 179 diagrams, 882 runtime tests, 67 voice tests of the summary, 459 console tests and 119 browser tests of Conversations and the Test Lab. The two voice endpoint files ran only in their summary part here; CI runs them completely. Product code has 700 new lines, which is the limit; the files in code/contracts are not counted. Project checks is pending, because this commit goes out together with this record; no job of a full run on this branch is known to have failed","request":{"selection":{"snapshot":{"feature":"736-conversation-summary","approval":"commit:7f4da4e328b7696ba44fe970940a2fd6925a41a7","head":"commit:f0084c578ca3e86a9d26583439dac75ca0c453f3","tree":"commit:16239ddcab10d9973a8c92ac7c3b595ea3b688ee","base":"commit:a20569a211929730efd89d1213151adf8f3bf048","inputs":{"spec":"sha256:28b708332631c840c18117f238258818bf011fc66e0a293a37b362dcc9a8d2d2","plan":"sha256:350ebfe97b3cc99d9437b9110dfdc4350539ee16f3e9af5c1b78d453b9330a35","tasks":"sha256:89bb87db3bb633fc478b9d712f19cab842b7dbf5c8b94af210e76c4928052366","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012","FR-013","FR-014"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US1/AC5","US1/AC6","US1/AC7","US1/AC8","US2/AC1","US2/AC2","US2/AC3","US3/AC1","US3/AC2","US3/AC3","US3/AC4","US3/AC5","US3/AC6","US4/AC1","US4/AC2","US4/AC3","US4/AC4","US4/AC5"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005"],"plan":["plan:the-end","plan:the-words","plan:the-wait","plan:the-limits","plan:the-request","plan:the-check","plan:the-storage","plan:the-log","plan:reading","plan:console-roles","plan:flow","plan:layout","plan:reading-order","plan:accessible-use","plan:diagram","plan:rollout","plan:recovery","plan:size"],"tasks":["T001","T002","T003","T004","T005","T006","T007","T008","T009","T010","T011","T012","T013","T014","T015"],"constitution":["constitution:I","constitution:II","constitution:III","constitution:IV","constitution:V","constitution:VI","constitution:VII","constitution:VIII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XVI","constitution:XVII","constitution:XVIII"],"tests":["test:form-and-check","test:service","test:free-place","test:load","test:voice-words","test:record-store","test:record-reads","test:setting","test:log-entry","test:page-state","test:export","test:browser","test:both-apps"]},"checks":["Project checks","ci.py check","ci.py e2e","documentation check","runtime feature tests","voice summary tests","management feature tests","browser tests of Conversations and the Test Lab"]},"ordinal":2,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"ci.py check":{"outcome":"success"},"ci.py e2e":{"outcome":"success"},"documentation check":{"outcome":"success"},"runtime feature tests":{"outcome":"success"},"voice summary tests":{"outcome":"success"},"management feature tests":{"outcome":"success"},"browser tests of Conversations and the Test Lab":{"outcome":"success"}}},"approval":"commit:7f4da4e328b7696ba44fe970940a2fd6925a41a7","snapshot":"snapshot:0d87ccb64a2a064ef907c500a740bdc3c7bd53abc14648b6ac6475a9d249c179","pass":2}
- 2027-01-02 — converged after 2 pass(es); Project checks pending
- 2027-01-02 — main is merged, and docs/stored-data.md has the row of the summary that T012 left open, plus the row for a call that goes on as text (feature 121)
- 2027-01-02 — review of 4124a14c: a page without summaries now also clears those of earlier pages and of the selected conversation, a password after a colon drops the summary, and the contract says that an older runtime can't read a record with a summary; tests first. Rejected with reasons: the order of the cards, the second at the end of the lifetime, and the wait for the end of a new turn. The maintainer's limit is now 720 new lines of product code for such findings
- 2027-01-02 — review of 5abb54ea: after a failed read of the list, the page asks for the role again and clears the loaded summaries for everybody but an editor; an editor keeps them. Tests for an editor, a tester and somebody without a role, for the next page and for a reload
