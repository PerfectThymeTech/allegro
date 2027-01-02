---
feature: 740-model-failure-fallback
issue: 740
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 5
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 4
converge_gap_passes: 3
updated: 2027-01-02
---

# Gate ledger: 740-model-failure-fallback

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

- 2027-01-02 — specified from issue 740; standard evidence because the intent, the pages, the end of a call and the stored record of a call change
- 2027-01-02 — agent decision (visual): the notice joins the existing card for things that need attention, and Test Lab gets one list for a pretended failure — both pages already have a place for this; a flow diagram is required because the order of the attempts is hard to follow in text
- 2027-01-02 — clarify round 1: 14 questions posted
- 2027-01-02 — scope compared on resume: the answers of round 1 move the new start of a broken voice to issue 758 and leave out the recorded sentence; the evidence track stays standard
- 2027-01-02 — clarify round 1: 14 answered, 0 deferred
- 2027-01-02 — agent decision Q15: a call whose voice breaks ends with the reason service not available until issue 758 — no voice is left, and the platform can act on the reason
- 2027-01-02 — agent decision Q16: one failure is one voice start that did not work or one text request without an answer within its limit — a break, an interruption or a fault of the store says little about the model
- 2027-01-02 — agent decision Q17: a broken model is tried last instead of never — a conversation should not end while one model might work
- 2027-01-02 — agent decision Q18: a call keeps its first text model, and each message of a text conversation picks anew — this follows the consequences that question 11 named, and each message is a start of its own
- 2027-01-02 — agent decision Q19: a call that ends because of the text models has no spoken goodbye — nothing could write it, and the platform speaks to the caller
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 1: 4 findings; size against the limit of the issue HIGH, tests that may change MEDIUM, tests of task T004 LOW, target of the notice LOW
- 2027-01-02 — agent decision Q21 (F2, MEDIUM): the spec names two more earlier rules that change — they follow from FR-007, FR-010 and FR-011, and the tests that state them must change
- 2027-01-02 — agent decision Q22 (F3, LOW): task T004 also runs the existing tests of refused starts — their expected end changes there
- 2027-01-02 — agent decision Q23 (F4, LOW): the button of the notice leads to the card Service health on Overview — the page that the trial used does not exist, and everyone who sees the notice can open the card
- 2027-01-02 — the spec changed by decision Q21, so clarify and all later gates are open again
- 2027-01-02 — clarify passed after 1 round(s); fresh scan of the changed spec found no remaining questions
- 2027-01-02 — plan checked against the changed spec; only the target of the notice changed
- 2027-01-02 — tasks checked against the changed spec; T004 and T007 are more exact
- 2027-01-02 — analyze pass 2: 1 finding(s) posted as questions
- 2027-01-02 — scope compared on resume: the answer to Q20 moves the notice on Overview and the pretended failures to issue 763, and the limit is 600 new lines; the evidence track stays standard
- 2027-01-02 — Q20 answered by marvinbuss with A, for presentation P757A1: https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307558161
- 2027-01-02 — agent decisions Q15, Q21, Q22 and Q23 confirmed by marvinbuss in the same comment; Q23 now belongs to issue 763
- 2027-01-02 — agent decision (visual): Test Lab shows the new sentence where it already says why a test ended — no new element is needed; this replaces the earlier visual decision, whose notice and list moved to issue 763
- 2027-01-02 — the spec changed by the answer to Q20, so clarify and all later gates are open again
- 2027-01-02 — clarify scan of the smaller scope: nothing left to ask; two statements corrected from the code, the cleanup status in the contract and what a screen reader hears at the end of a test, and a browser test added to T004
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks updated: T001 to T006 stay, T007 and T008 moved to issue 763
- 2027-01-02 — analyze pass 3: 1 finding, F5 MEDIUM; the management accepts only ready as the first message, so Test Lab would not show the sentence for a call that never began, and a simulated call would fail instead of waiting
- 2027-01-02 — agent decision Q24 (F5, MEDIUM): T004 also teaches the relay and the simulated calls this end — FR-010 asks for the sentence, and simulated calls keep their behavior; 17 more lines, an estimate
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks updated: T004 covers an end before ready
- 2027-01-02 — analyze passed after 4 pass(es); waiting for approval
- 2027-01-02 — scope compared on resume: issue, answers, approved design and diff; the only change is the wish for Q19 in the approval comment; no product code yet; the evidence track stays standard
- 2027-01-02 — Q25 answered by marvinbuss with approve, for the design at commit fb6cf599, with one change to Q19: https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307815388
- 2027-01-02 — Q19 replaced by marvinbuss, same comment, design at commit fb6cf599: while the voice works, a call that ends because of the text models first gets one fixed sentence, through the existing goodbye and its limits, if that needs at most about 20 lines; this supersedes the agent decision Q19
- 2027-01-02 — trial of the fixed sentence outside the repository: 15 new lines, so the condition of about 20 is met
- 2027-01-02 — the spec changed by the answer to Q19, so clarify and all later gates are open again
- 2027-01-02 — clarify scan of the spec with the fixed sentence: nothing left to ask; an end before the call is ready stays silent, because the call has not begun
- 2027-01-02 — plan, contract and T004 updated for the fixed sentence; about 555 new lines expected
- 2027-01-02 — analyze pass 5 on the changed documents: one gap, the existing goodbye tests were missing in the check of T004, fixed at once; no other finding
- 2027-01-02 — approved for implementation by marvinbuss: https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8307815388; the approval names the change to Q19 and its condition, and the documents differ from the approved design only by that change
- 2027-01-02 — agent decisions Q16, Q17, Q18, Q24 and the visual decision confirmed by marvinbuss in the same comment
- 2027-01-02 — scope compared before T001: issue, answers and approved design agree, no product code yet
- 2027-01-02 — T001 done: 55 new lines of product code so far, limit 600. Named backend and tools tests pass. In the quick check one plan test still expected that a second voice leaves the runtime as it is, now it expects the new settings and passes. Docs check passes
- 2027-01-02 — scope before T002 compared with the issue, the approved design and the diff: unchanged
- 2027-01-02 — T002 done: a third start goes to the other voice model within the same ten seconds. 181 new lines of product code so far, limit 600. The named tests pass, the new ones ten times in a row; the quick check and the docs check pass
- 2027-01-02 — scope before T003 compared with the issue, the approved design and the diff: unchanged
- 2027-01-02 — T003 is written but not ticked: lint, types and the 249 tests of its three files pass on this code. Open for T003: the quick check on the final code, the docs check, which was stopped before it had a result, and ten runs of the new tests that depend on time. Product lines so far: 418 of 600
- 2027-01-02 — paused after T002: session time budget
- 2027-01-02 — resumed: T003
- 2027-01-02 — marvinbuss raised the limit to 660 new lines of product code, so that nothing has to be left out, and asked for one push per task (https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8308759179). The approved plan and tasks still name 600; this entry counts
- 2027-01-02 — scope on resume compared with the issue, the new comment, the approved design and the diff: unchanged
- 2027-01-02 — T003 done: the three test files passed with 249 tests, the new tests passed ten times while the quick check was running, and the quick check and the docs check passed. 418 new product lines of 660.
- 2027-01-02 — scope before T004: unchanged. The issue, the answers, the approved documents and the full diff were compared; T004 adds only the end of a call and its contract, pages and tests.
- 2027-01-02 — correction to T003: one test outside its named files still expected the old behavior and failed since then, in test_slot_release_failures. A failed text request is now closed and settled at once, as decided in research.md, so the close finds nothing unconfirmed. The test and docs/runbooks/scaling.md now say so
- 2027-01-02 — T004 done: the named tests pass in backend and management, also those of the voice endpoint and the slot release, whose cases of a refused start or a broken voice now expect the new end. The new tests passed ten times while the docs check was running. The quick check and the docs check pass. 535 new product lines of 660. Left are about 125 for T005 and T006
- 2027-01-02 — paused after T004: session time budget
- 2027-01-02 — resumed: T005
- 2027-01-02 — scope on resume and before T005: unchanged. The issue, the newest comment, the approved documents and the full diff were compared; T005 adds only the end of a text conversation, its relay, tests and the event in the docs
- 2027-01-02 — T005 done: a text conversation ends with service unavailable after two messages in a row that no model answered. 452 backend tests and 95 management tests of the changed files, the quick check and the docs check pass. 561 of 660 new lines are used.
- 2027-01-02 — scope compared before T006: issue 740, the approved design and the diff including the open work are unchanged in scope. T006 covers the avoidance of a broken model, the log entries and the alarm. Impacts and required evidence stay the same.
- 2027-01-02 — correction to T003: ten more test cases outside its named files still expected that a failed text request stays open until the cap, nine in test_admission and one in test_conversation. They failed since T003. The approved spec, plan and research close such a request at once, so the tests were corrected and the product code was not changed for this
- 2027-01-02 — T006 done: a model that fails three times in a row within a minute is asked last for a minute, with a log entry and an alarm. 289 tests of its own files and of admission pass, and the wider tests that touch model failures pass after the correction above. The 13 cases that depend on time passed ten times. The quick check and the docs check pass. 659 of 660 new product lines are used. Not run: the terraform tests, because Terraform is not installed here, and the full suite, which CI runs
- 2027-01-02 — scope against the final diff: unchanged. Issue 740, the answers, the approved documents and the full diff including the open work were compared. The diff covers the six approved tasks; the notice on Overview and the pretended failures stay in issue 763 and the new start of a broken voice in issue 758. Impacts and required evidence stay the same
- 2027-01-02 — implementation complete
- 2027-01-02 — converge pass 1 was begun and not finished, so it counts as no pass. The product diff of backend, management and infrastructure was read against the requirements without a finding so far; the comparison of every requirement with its tests is still open. 183 management tests that use the changed voice double pass. Of 522 voice endpoint tests, 223 ran and passed before my time limit stopped them; the full suite in CI covers the rest
- 2027-01-02 — paused in converge after pass 0: session time budget
- 2027-01-02 — resumed: converge pass 1. T006 was saved and pushed by the platform as commit d18e779, with all six tasks ticked. The maintainer raised the limit to 700 new product lines as a reserve
- 2027-01-02 — scope on resume: unchanged. Issue 740, the newest comment, the approved documents and the full diff were compared; no work is added
- 2027-01-02 — converge pass 1 compared d18e779a with the approved design: no fault in the behavior, 4 gaps in the tests, next repair. T003: no test has a late answer of the first model; FR-007: every test replaces the 6 seconds; FR-010: no test states the words of the fixed sentence; US3 AC1: the test of a voice that never answers skips the outer time limit. T003 and T004 are open again, scope unchanged
- 2027-01-02 — T003 and T004 done again, tests only: a late answer with words of its own is dropped, the first words have 6 seconds, the fixed sentence is checked word by word, and a voice that never answers runs into the real time limit. Each new check failed when the behavior was broken on purpose and passed after the code was restored. The fixture now allows 1 second instead of 0.2, because the first request of a new process could take longer. 358 tests of the named files, 522 of the voice endpoint, 64 contract tests and the quick check pass
- 2027-01-02 — converge pass 2 compared e56bb611 with the approved design: no fault in the behavior, 1 gap, next repair. The native checks of run 53322203407 failed: test_browser_tests in the management, which runs the real runtime, still expects that a failed text request keeps its slot. research.md closes it at once since T003. My corrections before this one covered only backend tests. T003 is open again, scope unchanged
- 2027-01-02 — T003 done again, tests only: the management test now expects that a call without a working model ends before it is ready with service_unavailable, that its request holds no slot, and that the same tester can start again at once. It uses the real runtime and the real relay. Its file passes three times with 142 tests. No other management, journey or tools test still expects the old behavior
- 2027-01-02 — scope before pass 3: unchanged. Issue 740, the newest comment, the approved documents and the full diff were compared; the last repairs changed only tests
- 2027-01-02 — converge pass 3 compared 9f136597 with the approved design: no fault in the behavior, 1 gap, next repair. The runtime tests of run 53322203407 failed in 8 cases of tests/load/test_record_capacity.py, with 4191 passed. Its stand-in for a call, the class VoiceSession, lacks the field no_model that T004 added to the real one. T004 is open again, scope unchanged. Next: add the field next to context_limit, run that file, then pass 4
- 2027-01-02 — evidence of pass 3 on 9f136597: the management tests without the browser, the quick check with 1717 tests, the docs check with 179 diagrams and the 8 tests of the published contract pass. Both browser test jobs, the image smoke, the journey and the terraform tests passed in CI on d18e779a. Not run: the audit of dependencies, which CI skipped after the failure, and the full suite on the new head
- 2027-01-02 — paused in converge after pass 3: session time budget
- 2027-01-02 — resumed: T004, the stand-in of the load test, then converge pass 4. main up to cea271b1 was merged first, as the maintainer asked; no conflicts
- 2027-01-02 — scope on resume and before pass 4: unchanged. Issue 740, the newest comment, the approved documents and the full diff after the merge of main were compared; the repair changes one line of a test
- 2027-01-02 — T004 done again, tests only: the stand-in for a call in the load test has the field no_model. The whole file passes with 20 tests, 8 of which had failed in CI. No other hand-written stand-in lacks the field
- 2027-01-02 — implementation complete
- 2027-01-02 — converge pass 4 compared e2c4c255 with the approved design after the merge of main up to cea271b1: no gap, next eligible. Passed on this code: 1883 affected backend tests with the voice endpoint contract, the load test file with 20 tests, the quick check with 1718 tests, the management tests without the browser, the docs check with 183 diagrams. Pending: Project checks, which runs the full suite. Not run on this code: browser and terraform tests, which passed in CI on d18e779a, and the audit of dependencies, which CI has not run yet for this feature
- 2027-01-02 — final-reassessment {"type":"full","changes":"Issue 740, the newest comment, the approved spec, plan and tasks and the full diff to main were compared after the merge. Scope unchanged, no gap. Since pass 3 only one line of the load test changed. 659 of 700 new lines of product code. The checks and what was not run are in the entry of pass 4 before this one.","request":{"selection":{"snapshot":{"feature":"740-model-failure-fallback","approval":"commit:569492287799408fe335ad40cacae0f6f3dd68d4","head":"commit:e2c4c2558842b80b305ce20ab99bc22f511844fb","tree":"commit:11db9d7f4833aadeb6e8548e9fc19f5339c73937","base":"commit:cea271b1b6591ad0c77be3f44bb4e02245ef9a76","inputs":{"spec":"sha256:65bf7ac0a67596a0d0eef0a5a15637ee3a6b930d905e08ff5b21fd7e1ffc6692","plan":"sha256:549302697d5ddeac87b8bda9cee55638686fe59224b891ddd9fe8b1615fc8210","tasks":"sha256:39f5e337acf7b4f7eaeb6744c7b10c874016b32a645f4c004758f416437355e1","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012","FR-013","FR-014","FR-015","FR-016"],"acceptance":["US1/AC1","US1/AC2","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US2/AC5","US2/AC6","US3/AC1","US3/AC2","US3/AC3","US3/AC4","US3/AC5","US3/AC6","US4/AC1","US4/AC2","US4/AC3","US4/AC4"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005","SC-006"],"plan":["plan:voice-start","plan:text-request","plan:broken-models","plan:orderly-end","plan:log-and-alarm","plan:settings","plan:size"],"tasks":["T001","T002","T003","T004","T005","T006"],"constitution":["constitution:test-first","constitution:documentation","constitution:simplicity","constitution:privacy"],"tests":["test:model-failure","test:model-health","test:voice-endpoint","test:management","test:infrastructure","test:load"]},"checks":["backend affected tests","voice endpoint contract","load test file","quick check","management tests without browser","docs check","Project checks"]},"ordinal":4,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"backend affected tests":{"outcome":"success"},"voice endpoint contract":{"outcome":"success"},"load test file":{"outcome":"success"},"quick check":{"outcome":"success"},"management tests without browser":{"outcome":"success"},"docs check":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:569492287799408fe335ad40cacae0f6f3dd68d4","snapshot":"snapshot:c1530f9a0f3d41f77a33b2d86948aba179414da0c2e8dbcbe048095f21564f57","pass":4}
- 2027-01-02 — converged after 4 pass(es); Project checks pending
- 2027-01-02 — after pass 4, main up to 93aafb86 with pull request 754 was merged, as the maintainer asked. One conflict, two imports at the same place in composition.py, both kept. The stand-in of the load test now has actor_id and no_model. On the merged code the load test file passes with 20 tests, and 131 tests of this feature, the log and the load line pass. The full suite on the merged code is left to Project checks
- 2027-01-02 — review after converge: a text conversation that ends with service_unavailable was refused by the rule for text records in the contract and by the reader in the console, which would have hidden the whole page of conversations. Both accept the reason now, with a test for each. Found by the review of the pull request (5123682845)
- 2027-01-02 — spec review after converge, 5 findings: 4 fixed with tests (the other voice may begin in the last second; an answer without usable words counts as a failure; two silent text models no longer block the next request; only who wants a broken model tries it again), 1 rejected (a text conversation can go on after this end, as after every other end except a goodbye; now written in the contract). 726 new lines of product code; the maintainer raised the limit to 740 for these fixes
- 2027-01-02 — review (5123897089): a call now keeps the text model that passed its check, as the spec says; before, each turn asked the failed model first. With a test
- 2027-01-02 — spec review (5123970809): a completed answer without words or a tool call is a failure in a stream as well, and the log of requests says so. 733 new lines of product code
