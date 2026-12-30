---
feature: 606-voice-per-language
issue: 606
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

# Gate ledger: 606-voice-per-language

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

- 2026-12-30 — agent decision (visual): a list with one row per language below the voice cards of Channels, and no diagram in the spec — the first voice stays the main choice, and the rule is one sentence
- 2026-12-30 — clarify round 1: 4 question(s) posted
- 2026-12-30 — resumed with the answers of clarify round 1: issue 606, its linked plan and the default branch are unchanged since the spec, so the scope stays standard and nothing reopens
- 2026-12-30 — clarify round 1: 4 answered, 0 deferred
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — agent decision (voice platform rules): the start sentence also changes in the three older shipped voice rules for agents, not only in the voice instructions, because all of them say to start in English
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze pass 1: 9 finding(s), 6 MEDIUM and 3 LOW, no size limit exceeded; all settled as agent decisions
- 2026-12-30 — agent decision Q5 (C1, C2, C3, I3; MEDIUM and LOW): the two published contracts change in the same tasks as their fields, and the record contract 1.3.0 is part of this design — the constitution asks for contracts in the same change
- 2026-12-30 — agent decision Q6 (U1, U2, U3; MEDIUM): three edge cases of the spec get a test of their own, an unreadable catalog, a test on a draft or an earlier version, and a missing expected language — the spec promises them
- 2026-12-30 — agent decision Q7 (I1, I2; MEDIUM and LOW): the tasks name the test file that has the answers for a picked voice, and the record example uses the real field — both were wrong
- 2026-12-30 — analyze pass 2: 3 finding(s), 2 MEDIUM and 1 LOW; all settled as agent decisions
- 2026-12-30 — agent decision Q8 (U4, MEDIUM): a conversation takes the name of its voice from the catalog in the runtime status and shows the id if that cannot be read — the status already has the names, and the record stays small
- 2026-12-30 — agent decision Q9 (C4, U5; MEDIUM and LOW): the tasks name the two missing files of Test Lab, and people who only test still see Published voice — they do not receive voice settings today
- 2026-12-30 — agent decision (shown texts): Studio and Channels keep showing the stored text with its English start sentence, and the help text of the expected language explains it — no stored text changes
- 2026-12-30 — analyze pass 3: no findings, no size limit exceeded
- 2026-12-30 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-30 — approval question Q10 posted for the design at commit ea7f9fea
- 2026-12-30 — approved for implementation by marvinbuss at the design of commit ea7f9fea, with the agent decisions of Q10: https://github.com/PerfectThymeTech/allegro/pull/634#issuecomment-8225531816
- 2026-12-30 — instructions with the approval: one push per task; merge main only when 608 and 613 are both in it, at the latest in T010; the converge pass records Project checks as pending with its run number; the pull request stays a draft
- 2026-12-30 — scope check before T001: issue 606, its linked plan and the approved design are unchanged, and there is no code yet, so the scope stays standard and nothing reopens
- 2026-12-30 — T001: 16 new cases failed first because the settings, their version and the rule were unknown, and pass now; 174 tests of the three files and the quick check passed. The case that refuses other versions now uses 2.5.0, because 2.4.0 is the version of this feature
- 2026-12-30 — scope check before T002: the change so far is the runtime part of T001 as approved; issue and design are unchanged, nothing reopens
- 2026-12-30 — T002: 35 cases and the German call failed first because every text still said English, and pass now; 120 tests of the four files and the quick check passed. The size check needed no code: the shipped rules have at most 2 KiB, so a longer name of a language cannot exceed the limit, and one test covers it
- 2026-12-30 — scope check before T003: T001 and T002 are the approved runtime part; issue and design are unchanged, nothing reopens
- 2026-12-30 — T003 done: 4 backend cases and 1 management case failed first because the start permit refused the unknown field. Now 107 backend and 55 management tests of the task and the quick check pass.
- 2026-12-30 — scope check before T004: compared issue 606, the approved spec, plan and tasks at ea7f9fea and the diff so far; scope unchanged, the settings and their publishing rules follow the approved design
- 2026-12-30 — T004 done: 16 cases failed first because the settings were unknown; now all 384 tests of the task and the 59 of the draft review pass, and the quick check passes. Schema version 2.4.0, because 613 is not on main.
- 2026-12-30 — scope check before T005: issue, approved design and diff compared, no change in scope; main still has neither 608 nor 613, so it is not merged
- 2026-12-30 — T005 done: Channels has the card Languages with the expected language and one voice per language. Seen to fail first: seven unit tests, because the settings, the state and the rule did not exist, and the browser test, because the list was not on the page. Now the check command of the task passes with 49 tests, and the new browser test passed 12 times in a row, each time while other browser tests were running. A first wide run found two faults in the new test itself, not in the page: it assumed unchanged shared settings, and the module had no identity left. Both are fixed. The quick check passes with 1889 tests.
- 2026-12-30 — CodeQL ran on the changes of T001 to T005 but skipped its analysis because the database is too large, so it gives no result. Main has neither 608 nor 613 and no conflict with this branch, so it was not merged.
- 2026-12-30 — paused after T005: session time budget
- 2026-12-30 — resumed: T006
- 2026-12-30 — Scope check before T006: issue 606, the approved spec, plan, contracts and data model are unchanged since the approval, and the diff so far covers T001 to T005 only. The scope is unchanged. The maintainer asked for T006 to T009 now and leaves T010 and the converge pass for later. Main has neither 608 nor 613 and no conflict, so it is not merged.
- 2026-12-30 — T006 done: an editor or tester can choose the expected language of one voice test in Test Lab, and the test starts with its greeting and voice. Seen to fail first on the code before this task: the ticket refused the unknown field with 422, and the state did not know a language. Now the check command of the task, together with the revision tests, passes with 268 tests, and the quick check is green. The first wide run failed in the existing test of the send button at the text limit, for two reasons in this change. A note under the new field appeared for a moment while a text test started and moved the composer by 44 pixels; it now stays empty while a test starts or stops. The wider header also let the buttons move when the first turn arrived, so the second press of a double click landed between the messages and the composer and took the focus; the guard for such presses now covers that gap too. The existing test is unchanged and passed 10 times beside the full check, and so did the new browser test for a German test, two at a time. The cases for a draft and an earlier version are in the unit tests of the revision state, next to their helpers. The language is fixed while a voice test runs.
- 2026-12-30 — Scope check before T007: issue 606 and the approved spec, plan, contracts and data model are unchanged since the approval, and the diff covers T001 to T006 only. The scope is unchanged.
- 2026-12-30 — T007 done: a simulated caller can have an expected language, and both permits of its call name it, so the call starts in that language with its voice and the caller itself speaks with another one. Without a language the caller is stored byte for byte as before. Seen to fail first in a scratch copy with the tests but without the code: the caller refused the unknown field. Now the check command of the task, together with the tests of runs, passes with 325 tests in management and 16 in the runtime, and the quick check is green. The extended keyboard test in the browser was repeated in its three variants, two at a time beside the quick check: 25 runs passed and none failed before my time limit stopped the last 5. The language is put into the permits at one place that tries and runs share, services caller calls, so the other service files of the task did not have to change. A permit for text never names it.
- 2026-12-30 — Main now conflicts with this branch in one document, docs configuration-guide.md, and nowhere else. Main has neither 608 nor 613, and the maintainer asked to merge it only when both are in, so it is not merged; the merge in T010 resolves this.
- 2026-12-30 — paused after T007: session time budget
- 2026-12-30 — resumed: T008
- 2026-12-30 — Scope check before T008: issue 606 and the approved spec, plan, contracts and data model are unchanged since the approval, and the diff covers T001 to T007 only. The scope is unchanged. Main still has neither 608 nor 613. It has newer rules for the agents from 633 and one conflict in docs configuration-guide.md, which would otherwise be reasons to merge it, but the maintainer asked to merge it only when both are in, so it is not merged.
- 2026-12-30 — T008 done: a voice record stores the voice that answered, the runtime sends it only when asked, and the conversation names it. The tests failed first because the record had no voice. The task check passes in the runtime and in management (212 tests), the related record tests pass (118), and the quick check passes. The largest record with a voice still fits in one document.
- 2026-12-30 — scope check for T009: issue, approved design at ea7f9fea and full diff compared, unchanged. One fix in the configuration API belongs to FR-015 and T004
- 2026-12-30 — T009 done: Channels names a missing voice and a missing expected language until another choice. The unit tests failed first. The task check passed with 52 tests, the quick check with 1889 passed and 12 skipped, and the new browser test passed 10 of 10 runs, about half of them while the other tests ran
- 2026-12-30 — T009 found a defect of T004 against FR-015: when a published voice of a language left the catalog, the configuration API answered 503 to every read and refused every publication, because it did not compare with the published version. A contract test failed first with 503, the API now passes the published version to the checks, and 301 related tests passed
- 2026-12-30 — T010 waits: #608 is on main since 2026-12-30, #613 is still open. The maintainer asked to merge main only when both are in it, so main is not merged although docs/configuration-guide.md conflicts. CodeQL skipped its analysis because the database is too large
- 2026-12-30 — paused after T009: T010 and converge need #613 on main
- 2026-12-30 — resumed: merge of main at the request of the maintainer, without waiting for 613. Scope check: issue 606 and the approved spec, plan and tasks are unchanged, and the scope is unchanged
- 2026-12-30 — Main merged with 608 in it. Conflicts in docs configuration-guide.md and in two places of the runtime service conversation.py; both sides are kept. Checked where 608 meets this feature: the greeting, the goodbye and every agent step still get the language of the call, the first sentence of an answer and the listening sounds do not depend on it, and schema 2.4.0 is still free on main
- 2026-12-30 — Tests on the joined state: 1590 affected runtime tests, 30 of the 342 tests of the voice endpoint for the greeting and the start, all 82 tests of the early first sentence from 608, 27 end-to-end tests before the fix below, 154 browser tests of Channels and Test Lab. The affected management tests without a browser had 5 failures of 1648, all in test_live_composition.py. After the fix, 481 tests of the related modules pass
- 2026-12-30 — The 5 failures were there before the merge and come from T006 and T009, because this module was not run then. Publishing read the live revision again for requests that are invalid anyway, and a test start with only a voice looked at the languages of the catalog. Both are fixed and the tests are unchanged
- 2026-12-30 — The quick check on this state was stopped by a time limit in its last test part, at 80 percent and without a failure. The full suite has not run on it
- 2026-12-30 — paused after the merge of main: T010 and converge need 613 on main, and the maintainer asks to continue then
- 2026-12-30 — resumed by an automatic continuation: 613 is still open, so T010 and converge wait. Scope unchanged. This session finishes the checks of the joined state that the last one left open
- 2026-12-30 — Finished the open checks of the joined state, without a code change: the quick check passes completely, all 342 tests of the voice endpoint, all 27 end-to-end tests and all 6444 management tests without a browser pass. The CodeQL check of GitHub on the pushed head is green, also for Python. The whole runtime suite and all browser tests have not run together on this state
- 2026-12-30 — paused before T010: 613 is still open, its ten review threads are resolved and its checks are running. Main has one new commit, the harness upgrade of 639, which is merged together with 613 because the maintainer asked for no other merges
- 2026-12-30 — resumed: 613 is on main, so main is merged and T010 comes next, then converge. Scope check: issue 606 and the approved spec, plan and tasks are unchanged
- 2026-12-30 — Main merged with 613, 612, 636, 641 and 639 in it, 18 conflicts, both sides kept everywhere. This feature now uses schema version 2.5.0, because 2.4.0 belongs to 613; the approved texts keep naming 2.4.0, as T010 allows. 638 has to take the next one if it merges later
- 2026-12-30 — T010 done: a German call asks for a German greeting with the German words. The tests found one gap: when the model left the half sentence out and its text was too short to show its language, the application added the English words in a German call, or English own words. The language of the call now decides for such a text, in the greeting and in the first answer. The new unit tests failed first, and the two tests of the wiring fail when the language is not passed on. The checks of T010 are among 616 runtime tests that passed; 563 management tests and the quick check with 1629 passed and 12 skipped also pass
- 2026-12-30 — implementation complete. Scope compared with the approval of ea7f9fea and with the whole diff: unchanged. The code of T010 is in commit 5ff1b5ef, whose title names only the ledger, because two commit commands ran at once
- 2026-12-30 — converge pass 1, full, initial, on 5ff1b5ef: all requirements, scenarios, plan decisions, tasks and principles compared; code complete; one gap: no test runs both applications for a call in German and one in English, SC-002, medium, in scope. End-to-end tests first failed because their environment still had the applications from before the merge; rebuilt, 28 pass. next repair: T011
- 2026-12-30 — T011 done: one end-to-end test runs both applications with a German and an English voice test. It passes, and it fails with the general voice in both calls when the runtime ignores the language of the permit
