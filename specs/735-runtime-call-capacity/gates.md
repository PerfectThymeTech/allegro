---
feature: 735-runtime-call-capacity
issue: 735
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
converge_passes: 3
converge_gap_passes: 2
updated: 2027-01-02
---

# Gate ledger: 735-runtime-call-capacity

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

- 2027-01-02 — agent decision (visual): one table with a row for each number of calls and one sentence below it; no diagram, because the result is only numbers
- 2027-01-02 — clarify round 1: 4 question(s) posted
- 2027-01-02 — scope recheck on resume: issue 735 is unchanged, the branch holds only the feature artifacts, and the answers keep the recorded impacts; nothing was approved before
- 2027-01-02 — clarify round 1: 4 answered, 0 deferred
- 2027-01-02 — agent decision Q5 (FR-004, added time): count only the time in which no model was working for the call, including the wait for the database — a trial showed that a deliberate wait for the voice would otherwise look like slowness of the runtime
- 2027-01-02 — agent decision Q6 (FR-004, late sound): from the moment a piece is due until it arrives, for each direction — a piece that waits for permission to be sent is late for the listener too
- 2027-01-02 — trial outside the repository: the real runtime as its own program held five calls with half a processor and 1 GB; it is feasible without a new dependency
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 1 on commit 602f3af9: 5 findings, 2 medium and 3 low, all settled by agent decisions
- 2027-01-02 — agent decision Q7 (F1, MEDIUM): T003 raises the bound of the stored record in the command's process and tests 100 and 101 calls — otherwise the full run would be the first to try more than five
- 2027-01-02 — agent decision Q8 (F2, MEDIUM): wait up to 10 seconds after the measured time for answers to its requests — otherwise the short version can fail by chance and the handover weighs too much
- 2027-01-02 — agent decision Q9 (F3, LOW): the research names two more places with a five and why they refuse no call — so nobody has to search again
- 2027-01-02 — agent decision Q10 (F4, LOW): T004 also tests the exit codes, the allowed number of calls and one person per call — the contract and an edge case had no check
- 2027-01-02 — agent decision Q11 (F5, LOW): the comparison is checked with two short runs — the full run comes only in T007
- 2027-01-02 — plan and tasks updated with the fixes of analyze pass 1
- 2027-01-02 — analyze pass 2 on commit 767a6703: 1 medium finding, settled by an agent decision; the fixes of pass 1 hold
- 2027-01-02 — agent decision Q12 (F6, MEDIUM): a missing answer counts as slower than the limit, sound that still waits counts with its delay so far, and steps with lost calls are marked — in a trial with 100 calls, 88 were lost and the rest looked faster than 20 calls
- 2027-01-02 — plan and tasks updated with the fix of analyze pass 2
- 2027-01-02 — analyze pass 3 on commit 80e9aad9: no findings, 13 of 13 requirements and 6 of 6 success criteria covered
- 2027-01-02 — analyze passed after 3 pass(es); waiting for approval
- 2027-01-02 — approval question Q13 posted for the design at commit 80e9aad9
- 2027-01-02 — approved for implementation by @marvinbuss
- 2027-01-02 — source of the approval: https://github.com/PerfectThymeTech/allegro/pull/753#issuecomment-8306220625 for the design at commit 80e9aad9; it also confirms the agent decisions Q5 to Q12
- 2027-01-02 — scope recheck on resume: issue 735 and the approved design are unchanged; the approval adds a step with 10 calls and a second table with two processors, without new options. T008 adds both within FR-011, so no gate reopens
- 2027-01-02 — size of the command: @marvinbuss allows about 650 lines instead of 600 in the approval comment
- 2027-01-02 — scope recheck before T001: issue 735, the approved design and the diff agree; only the limit becomes an argument and no setting reaches it
- 2027-01-02 — T001: 14 new lines of product code; the 175 tests of test_admission and all 522 tests of the voice endpoint pass, and the quick check passes
- 2027-01-02 — scope recheck before T002: unchanged. T002: 26 tests of the figures and the table pass. The steps also hold the number of handovers, so that a run without them is noticed; the data model names it
- 2027-01-02 — scope recheck before T003: the issue, the approval and the approved design are unchanged, and the changes stay in the tests; nothing reopens
- 2027-01-02 — T003 done: the four tests and the quick check passed. Found and fixed while checking with five calls: two callers carried a constant delay of 0.1 seconds from the start of the calls into the measured time, because the runtime lets sound in only at the speed of speech. Callers are now silent for one second before the measured time. Waiting during it still counts as late, as the plan says. A real browser drops such sound instead of keeping it, and the documentation will say so
- 2027-01-02 — scope recheck before T004: the issue, the approval and the approved design are unchanged, and the changes stay in the tests; nothing reopens
- 2027-01-02 — T004 done: the tests of the file and the quick check passed, and ten real runs of the short version, two at a time, passed too. Size of the command: 1026 lines with blank lines, so above the 650 lines that the approval allows. The parts that the plan names as removable are only about 75 lines. All approved functions stay, and the reply to the approval says so
- 2027-01-02 — scope recheck before T005: the issue, the approval and the approved design are unchanged, and the changes stay in the tests; nothing reopens
- 2027-01-02 — T005 done: the 36 unit tests and the quick check passed. Two runs with five calls and 30 seconds: the second one, with a database slower by 100 ms, shows the old value next to each new one, a longer added time and exit code 0. It also lost three of the five calls. The stand-in answers side by side and only checks versions, so it does not slow itself down. Why the runtime ended the calls is still open and has to be looked at before the list of what to change first is written
- 2027-01-02 — T006 is written but not ticked: the whole test file passed in 43 seconds, and the three new tests passed ten times next to the quick check. An earlier repetition failed because the script for it made the programs ignore Ctrl+C, not because of the command. Still missing is the quick check with this state. The docs check needs Chromium, otherwise Project checks runs it
- 2027-01-02 — next: quick check and tick of T006, find out why calls end with a database slower by 100 ms, then the two full runs of about 15 minutes each on an otherwise idle computer for T007 and T008. Change PROCESSORS in the command to 2 for the second one
- 2027-01-02 — paused after T005: session time budget
- 2027-01-02 — resumed: merge of main, then the finding with the slow database, T006, T007 and T008. The maintainer accepts up to 1100 lines for the command and wants nothing left out and nothing added
- 2027-01-02 — scope recheck before T006: main is merged without conflict, the issue, the approval and the approved design are unchanged, and all changes stay in the tests; nothing reopens. The change for a slow moment of the database, pull request 710, was already in the base of this branch, so the first finding included it
- 2027-01-02 — mistake found and fixed in the command: a simulated caller took a single failed answer for the end of the call, although the runtime and the browser keep such a call. A failing test came first. The reason runtime unavailable of the earlier finding came from this mistake
- 2027-01-02 — finding repeated with five calls, 30 seconds and a database slower by 100 ms: one of five calls still ends too early with authority unavailable. The idle clock is renewed in renew_idle of services/admission.py, line 787, with at most one second for everything. A try takes about 0.37 seconds, and a conflict with another call starts a new one. It is not repaired here; the maintainer opens a bug
- 2027-01-02 — T006 done: the quick check passed on the final state with 1712 tests, and the changed test passed
- 2027-01-02 — Scope recheck before T007: the issue, the approved design and the full diff still match. The maintainer allowed up to 1,100 lines for the command and asked for nothing else new.
- 2027-01-02 — Finding with the database 100 ms slower repeated on f218defb with five calls, 30 seconds and half a processor: 2 of 5 calls ended with authority_unavailable. The limit is 1 second for the whole operation in renew_idle, admission.py line 787. The slower database repair of pull request 710 was already in the base and does not cover it.
- 2027-01-02 — T007 not done: the first full run on 0883ad91 is not usable from 20 calls on, because the command let all calls share one connection pool to the models. Fixed in f218defb with a failing test first. Both full runs must be repeated. The steps with 5 and 10 calls held all calls: 0.16 and 0.29 processors, 99 percent of the caller sound at most 25 and 135 ms late.
- 2027-01-02 — Short runs on f218defb with 20 calls for 20 seconds: no call held, with half a processor and with two, at 0.33 and 0.37 processors used. 19 and 20 calls ended with control_queue_full, voice.py lines 572 and 613, 64 pieces. Cause tested with a temporary uncommitted change: each piece of sound checks the shared record behind one lock, and every write makes the kept state invalid, admission.py line 227. Without that condition control_queue_full is gone and the calls end through conflicts on the same record instead. For the list of what to change first.
- 2027-01-02 — paused after the repair of the shared connections, before T007: session time budget. The quick check has not run on f218defb; its lint and format checks passed.
- 2027-01-02 — resumed: T007, the full run with half a processor. Scope recheck: the comment of marvinbuss of 2 January asks only for the two approved runs, the tables and the list, and names the issues 762 and 767 for that list. Issue, spec, plan, tasks and the full diff are unchanged in scope, and no approved obligation is lost. The default branch is not merged: it has one unrelated change of the management application, no conflict and no changed rules.
- 2027-01-02 — First full run with half a processor and 1 GB on fd652217, clean, AMD EPYC 7763 with 4 processors, five steps in 17 minutes and 8 seconds. 5 calls are carried, with 0.16 processors and 99 percent of the caller sound at most 27 ms late. 10 calls are held, but their sound is 102 ms late, just above the limit of 100. With 20, 50 and 100 calls none lasted to the end. The table and the list with the issues 762 and 767 are in docs/capacity.md. T007 stays open until the docs check has run, because it would disturb the second run.
- 2027-01-02 — Second full run with two processors and 1 GB on fd652217, same computer, five steps in 15 minutes and 7 seconds; only the constant for the processors was changed for the start and is restored. 5 and 10 calls are carried, 10 only just, with 0.31 processors and sound of the callers at most 83 ms late against 102 with half a processor. With 20, 50 and 100 calls none lasted to the end. In the first run the step with 10 calls took about 2 minutes and 23 seconds, so the four steps of the issue took about 14 minutes and 45 seconds, below the limit of 15.
- 2027-01-02 — T007 and T008 done: docs/capacity.md has both tables with five steps, as saved by the command, with the limits, the commit, the computer, what breaks first and the list with the issues 762 and 767. The docs check passed on this state with 1,788 documents and 178 diagrams.
- 2027-01-02 — quick check passed with 1712 tests and 12 skipped, tests of the command, the report and the admission passed with 226, docs check passed, all on the code and documents of this push
- 2027-01-02 — paused in converge after pass 0: session time budget
- 2027-01-02 — resumed: converge pass 1. Scope recheck: the issue, the approval, the spec, the plan and the approved tasks are unchanged, and the full diff stays inside them. Main has no conflict and no changed agent rules, so it is not merged
- 2027-01-02 — converge pass 1 on head 06c460c2: everything compared, next is repair. No wrong behavior found, and the quick check and the tests of the command pass. Three gaps, all MEDIUM, are missing tests: in a copy where the stand-ins for the models answered at once, the limit of the processor was gone, the slower options were ignored and waiting sound was left out, all 51 tests of the command still passed. Tasks T009 (FR-006), T010 (FR-007) and T011 (FR-004)
- 2027-01-02 — T009, T010 and T011 done: the nine new test cases failed in the copy with the broken behaviors and pass on the real command, which is unchanged. The lint check first found a missing note in the new test of T011, fixed in 17e78c53. Then the quick check passed with 1712 tests and 12 skipped, and the 60 tests of the command and its report passed in 44 seconds together. The docs check passed with 1,788 documents and 178 diagrams
- 2027-01-02 — converge pass 2 on head 4742d438: everything compared again, next is repair. T009 to T011 closed the gaps of pass 1. No wrong behavior found. Each of twelve behaviors was broken alone in a copy. Two gaps remain, both MEDIUM and missing tests: nothing notices other default steps, another time or a command that stops after a step that is not carried, and nothing notices when the runtime of the command stays at five calls. Tasks T012 (FR-002) and T013 (FR-005) appended. The lock limit in release of admission.py is no gap: it only concerns calls of another process, and the command starts with an empty database
- 2027-01-02 — scope compared again before adding work: issue, approved design and the whole diff are unchanged in intent, and the follow-ups add tests only. While repeating the trials for T012 and T013, more links between the command and its figures were broken one at a time in a copy. Tests missed some of them, without any wrong behavior: what the result names (T014, FR-010) and which values count (T015, FR-004)
- 2027-01-02 — T012 to T015 done, tests only. Each new test passes on the real command and failed in a copy with its behavior broken, one at a time: default steps, default time, stopping after a step that is not carried, the two places that raise the limit, the version of the code, the computer, the times, a slower time, missing answers, sound outside the measured time in both directions, late callers and late stand-ins. The first version of the test for late callers proved nothing and was corrected. Quick check passed with 1712 tests and 12 skipped. The 64 tests of the command and its report passed in 52 seconds together, the short version alone in 31
- 2027-01-02 — final-reassessment {"type":"full","changes":"Pass 3 compared the issue, the maintainer comments, the approved spec, plan and tasks, and the complete diff to main including all commits of this session. Scope is unchanged. Since the last session only the test file of the command and the files of this feature changed; the command and the product code did not, so the measured tables stay valid. No gap was found. Evidence on the final code: the quick check passed with 1712 tests and 12 skipped; the tests of the command and its report passed with 64 tests in 52 seconds, the short version alone in 31 seconds; the docs check passed freshly with 1788 documents and 178 diagrams. Project checks is pending. In its last full run, https://github.com/PerfectThymeTech/allegro/actions/runs/53310073554, no job failed by itself: three test jobs were cancelled by a later push, and the summary job is red only because of that.","request":{"selection":{"snapshot":{"feature":"735-runtime-call-capacity","approval":"commit:6f71cb0c54b9ff3701e1a48a9668836858694046","head":"commit:645bfd9aa5cc3ea452c3a9c494acdd38c9852628","tree":"commit:bec05357c55e0d91c2628300c3115a1be750e1b9","base":"commit:912135b720393b47ce4b77245159be075a5ba534","inputs":{"spec":"sha256:fc8a4424ea68a6f06e586e9d395ad2d706e8e730e7b97fafb7ffe1db19126959","plan":"sha256:b4e09bdab75ac0d508b85217d3c0772ec42a118367d5b7aeef834c291bcc53d9","tasks":"sha256:166f2e0aca53bd35f8cc1138e491dc77117556d11702c6d4aac3861327d68a51","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012","FR-013"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US1/AC5","US1/AC6","US2/AC1","US2/AC2","US3/AC1","US3/AC2"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005","SC-006"],"plan":["plan:runtime-program","plan:stand-ins","plan:command","plan:figures","plan:processor-and-memory","plan:limit-as-parameter","plan:ci","plan:size","plan:what-it-cannot-show","plan:left-out","plan:risks"],"tasks":["T001","T002","T003","T004","T005","T006","T007","T008","T009","T010","T011","T012","T013","T014","T015"],"constitution":["constitution:II","constitution:III","constitution:VI","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XV","constitution:XVI","constitution:XVIII"],"tests":["test:figures","test:limit","test:sixth-call","test:stand-ins","test:short-version","test:failures","test:full-runs"]},"checks":["Project checks","Quick check","Command tests","Docs check"]},"ordinal":3,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"Quick check":{"outcome":"success"},"Command tests":{"outcome":"success"},"Docs check":{"outcome":"success"}}},"approval":"commit:6f71cb0c54b9ff3701e1a48a9668836858694046","snapshot":"snapshot:caad929c65c8d318778283cf38b58b78456533bed9e4f3f066aad7ad0af41869","pass":3}
- 2027-01-02 — converged after 3 pass(es); Project checks pending
- 2027-01-02 — review of b089c340: a step now also needs one handover for each held call, a damaged file for --compare and a duration that isn't above zero end the command with 2, each with tests that fail on the old code; the tables in docs/capacity.md don't change. The finding about the process of systemd-run is not a fault, because with --scope it replaces itself with the command
- 2027-01-02 — review of b089c340, two more points: a comparison keeps each step when a run measured a number of calls twice, and a negative, endless or wrong extra time also ends the command with 2; new tests for both
- 2027-01-02 — main with feature 749 is merged; one conflict in docs/capacity.md, both sides only added a section. The page now starts with the results after the repair of issue 762, measured by its pull request 768, and says that the other tables are from before it
