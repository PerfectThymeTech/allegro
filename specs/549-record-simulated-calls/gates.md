---
feature: 549-record-simulated-calls
issue: 549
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
converge_passes: 2
converge_gap_passes: 1
updated: 2026-12-29
---

# Gate ledger: 549-record-simulated-calls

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

- 2026-12-29 — agent decision (visual): the choice stands before the start button, the player between outcome and transcript, and one delete button per run — the pages keep their reading order and the player of Test Lab is reused
- 2026-12-29 — clarify round 1: 3 question(s) posted
- 2026-12-29 — clarify round 1: 3 answered, 0 deferred
- 2026-12-29 — agent decision Q4 (clarify): recordings are reachable only for the call or run that a page shows — the pages keep no history today, and older recordings expire after 30 days
- 2026-12-29 — agent decision Q5 (clarify): Quality lists every recorded call of the shown run — its page opens only failed conversations today, so a call that passed could never be played
- 2026-12-29 — clarify passed after 1 round; fresh scan found no remaining questions, two agent decisions recorded
- 2026-12-29 — plan done: signed claim with the starter as owner, a status field that shows the support of the runtime, console before runtime at the rollout, and a server check that a run has ended before its recordings are deleted
- 2026-12-29 — tasks done: four tasks in the order of the maintainer, first one recorded call, then runs on Quality, then deleting
- 2026-12-29 — analyze pass 1: five findings F1 to F5, none above MEDIUM
- 2026-12-29 — agent decision Q6 (F1 and F4, MEDIUM): each task names the page text, documents and runbooks that it makes wrong — a text that says never recorded must not outlive the change
- 2026-12-29 — agent decision Q7 (F2, MEDIUM; F3 and F5, LOW): tasks also check the shared parts of Quality, two edge cases, and lint and documents before each push — a push must not break a page that shares the dialog
- 2026-12-29 — analyze pass 2: three LOW findings F6 to F8; F6 changes a line of the plan, so the tasks were checked again
- 2026-12-29 — agent decision Q8 (F6, LOW): after a call without a recording only one sentence shows, that it was not recorded — the spec allows exactly one sentence
- 2026-12-29 — agent decision Q9 (F7 and F8, LOW): a test that starting one player stops the other, and a quickstart with every test file of the tasks — both were named in the design but not checked
- 2026-12-29 — analyze pass 3: a fresh pass over all artifacts found nothing
- 2026-12-29 — analyze passed after 3 passes; waiting for approval
- 2026-12-29 — planned deferral, takes effect only with the approval (Q3, constitution X): the independent review of application, security and privacy waits for the finished code. Reason: the change can be undone, merging deploys nothing, recording is off in every environment, and one person uses int with made-up data. Proof before the merge: tests that nothing is recorded without the choice or while recording is off, and that existing calls and records stay as they are. Owner: marvinbuss, who arranges the review by an independent agent. Activation issue: #267. Before other people get access the owners review again, see #297
- 2026-12-29 — correction to the planned deferral: recording is off in int only until PR #548 is merged and deployed. From then on the pinned images keep this feature inactive in int, because they do not contain it, and the first image with it is the activation. So the review has to be finished and its findings resolved before that image is pinned for int, as the plan says. Going back is possible as described under Recovery in the plan: older consoles cannot read calls and runs that were started with the choice, and a deleted recording cannot be restored
- 2026-12-29 — approved for implementation by @marvinbuss, with the visual decision and the agent decisions Q4 to Q9. The approval defers the independent review of application, security and privacy to the finished code: an independent review agent does it before an image with this feature is pinned for int, and the result goes to #267. The reviews by the owners stay due before other people get access, see #297
- 2026-12-29 — scope compared before T001: issue, approved design and diff agree, the branch changes only this feature directory
- 2026-12-29 — the ledger check before T001 failed once and passed after the full history was fetched and the approval was committed. Which of the two was needed was not checked; the shallow clone is the likely cause. main had nothing new
- 2026-12-29 — T001 done: 21 runtime and 9 console tests failed first for the missing behavior, then the named files passed with 146 in the runtime and 91 in the console. The whole voice endpoint file passed with 337, the shared vectors with 10, the new connection tests 10 of 10 times beside another running suite, and the quick check passed. The refusal of a claim on the caller side is tested in the permit vector and the caller endpoint tests, so the unit file of the caller voice got no new test
- 2026-12-29 — scope before T002: issue 549, the design approved at 9eda07dd and the diff of T001 compared; scope, impacts and obligations are unchanged
- 2026-12-29 — T002 done: the 12 named test files passed with 417 tests in two runs, the journeys of the callers page alone and the other files together. The quick check passed with 1675 tests and 12 skipped. The two new browser tests, which are three cases, passed 10 of 10 times, some of them beside the quick check. The service and model tests were written before the code, the state, browser and contract tests after it. The code was pushed before the repeats were finished, so the tick follows in its own commit
- 2026-12-29 — merged main with 541 and 548 without conflicts after the tests of T002. It changed no code of the runtime or the console. With 548 recording is on in int, so the review for 267 has to come before an image with this feature is pinned there
- 2026-12-29 — CodeQL gave no result in this session, because it skipped the analysis for the size of the database
- 2026-12-29 — paused after T002: session time budget
- 2026-12-29 — resumed: T003
- 2026-12-29 — scope before T003: issue 549, the design approved at 9eda07dd and the diff of T001 and T002 compared; scope, impacts and obligations are unchanged
- 2026-12-29 — T003 done: the tests that need the new code failed on the old code for the expected reasons and pass now. The files the task names pass, the recorded Quality journey passed ten of ten times, and the quick check passes with 1679 tests. Also fixed in services/turn_taking.py: a call in which the caller never spoke raised an error when its waits were measured, which a recorded call can now show. Not tried with a real call.
- 2026-12-29 — Before T004: compared the issue, the approved spec, plan and tasks, and the diff including T003. The scope is unchanged and every approved obligation stays. T004 is the deletion that the plan describes. live.py needs no change because composition.py does the wiring, and a test covers it.
- 2026-12-29 — T004 done: the starter can delete the recordings of a call or run from a minute after its end. Tests first: without the behaviour 11 tests failed and 279 passed, for example a run that goes on lost its recordings and an unreadable storage counted as deleted. With it the five fast files pass with 290 tests, the browser file of the callers with 14 and the one of Quality with 3. The new browser test of deleting passed 10 of 10 times. The quick check passes. Nothing was tried with a real call.
- 2026-12-29 — Scope after T004: compared issue 549, the approved spec, plan and tasks, and the full diff against main. Spec, plan and task wording are as approved, only the ticks changed. No shared asset or infrastructure is part of the diff. Every approved obligation stays, with the independent review deferred as approved.
- 2026-12-29 — implementation complete
- 2026-12-29 — paused in converge after pass 0: session time budget. No comparison was made. A full pass needs the finished CI of the pushed head and more than the four minutes that were left before the reserve.
- 2026-12-29 — CI of the T003 commit failed in one management test of the relay in test_browser_tests.py. T001 made the owner required in the claim of simulated calls, as the approved contract says, and this older test still built a claim without it. The test has the owner now, failed before and passes after. No other test builds such a claim. The other application jobs of that CI run were cancelled, so the next pass needs a finished CI run of the new head.
- 2026-12-29 — paused in converge after pass 0: session time budget. No comparison was made yet.
- 2026-12-29 — resumed: first converge pass
- 2026-12-29 — scope compared before pass 1 with the approved design, issue 549 and the full diff: scope, impacts and obligations are unchanged since the approval, only ledger, ticks and one line of the answered questions differ
- 2026-12-29 — converge pass 1, full, initial comparison at b4ee6af, all 68 sources checked, 4 gaps, next repair: T005 for FR-004 high, T006 for the test of runs on Quality high, T007 for SC-005 medium, T008 for US1/AC2 medium. Harness checks passed. Project checks failed in https://github.com/PerfectThymeTech/allegro/actions/runs/52519659923/job/162485794411 in one test that still expected the state before T004, which is T006. The appended tasks stay in the approved scope
- 2026-12-29 — T005 done: the new unit test for a recorded call in which nobody spoke failed first because the conversation had no start time, and passes now that both times come from the call. The four named files pass, with the browser tests of Quality
- 2026-12-29 — T006 done: the test failed in CI and here because it expected no ID for the starter. It passes now, and it failed again when the owner check was taken out for a trial
- 2026-12-29 — T007 done: the new browser check failed first because the empty live region was not displayed, and passes now. The browser tests of the callers and of Quality pass
- 2026-12-29 — T008 done: one call of a simulated caller runs through both real apps with and without the choice. With it, one recording is stored and its starter plays both voices. Without it, nothing is stored. The end-to-end suite passes with 24 tests
- 2026-12-29 — implementation of T005 to T008 done; quick check passes
- 2026-12-29 — scope compared before and after pass 2 with the approved design, issue 549 and the full diff: scope, impacts and obligations are unchanged, only ledger, ticks, the four in-scope tasks of pass 1 and one line of the answered questions differ
- 2026-12-29 — converge pass 2, focused, from b4ee6af to 19fb374, 37 of 72 sources checked: the four gaps of pass 1 and everything that uses the changed files. All four gaps are resolved by T005 to T008, no new gap, next final. Checked on 19fb374 here: 505 management tests, 65 runtime tests, 24 end to end tests, 51 contract tests and the quick check, all green. Harness checks passed in https://github.com/PerfectThymeTech/allegro/actions/runs/52524283462
- 2026-12-29 — paused in converge after pass 2: the final full pass needs a finished green CI run of the pushed head, and a run takes about 25 minutes, longer than the time left before the reserve
- 2026-12-29 — resumed: findings of the independent review from comments 8186502522 and 8186586873, then the final converge pass
- 2026-12-29 — design gates reopened: the maintainer decided the wording of FR-002 and FR-008 in https://github.com/PerfectThymeTech/allegro/pull/550#issuecomment-8186502522 and https://github.com/PerfectThymeTech/allegro/pull/550#issuecomment-8186586873
- 2026-12-29 — clarify and analyze checked again for the two sentences: no question is open, plan and existing tasks still fit, no finding; compared with issue 549, the approved design and the full diff, the scope is unchanged
- 2026-12-29 — approval by marvinbuss in the two comments above: he decided the changes himself and wrote that they stay within the approved scope and need no new question or approval; tasks T009 to T012 added for the findings of the independent review
- 2026-12-29 — T010 done: before the fix the three cases with a recording in the new test of test_caller_tries.py failed, because the call before stayed the last one. Now all six cases pass, for a broken connection and for End call before the greeting, here and on another instance. test_caller_tries.py and test_callers_state.py: 121 passed.
- 2026-12-29 — T012 done: docs/security.md says that the pages delete all recordings together and the API also a single one. The diagram in docs/architecture.md shows the separate requests for the levels and the sound, and the deletion. ci.py check passes.
- 2026-12-29 — T009 done: both runtime tests and the end to end test failed first, because the recording was stored as failed with model_failure and the session ended with WebSocketDisconnected. They pass now, with one recording stored as complete, no recording.failed and no test.session.failure. The stand-in for the connection refuses every send after it was closed. Five older cases expected exactly one release and now check that the first one is without a failure. test_recording_failures.py: 21 passed, the 55 cases of the changed older test passed, the rest of test_voice_endpoint.py and test_voice_session_end.py passed before that. ci.py e2e: 24 passed.
- 2026-12-29 — T011 done: the sentence stands with the player and only there. test_callers.py: 14 passed, test_quality.py: 3 passed.
- 2026-12-29 — implementation of T009 to T012 done; quick check passes; main merged with 557
- 2026-12-29 — CodeQL gave no result for Python in this session, because it skipped the analysis for the size of the database
- 2026-12-29 — paused in converge after pass 2: the final full pass needs a finished green CI run of the pushed head, and a run takes about 25 minutes, longer than the time left before the reserve
