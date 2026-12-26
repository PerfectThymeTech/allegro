---
feature: 142-test-lab-voice-session
issue: 142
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
converge: in-progress
converge_passes: 1
converge_gap_passes: 1
updated: 2026-12-26
review_rounds: 0
---

# Gate ledger: 142-test-lab-voice-session

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Don't mark a gate as passed
on the human's behalf.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |
| `review_rounds` | Rounds of automated review triage on the pull request (decisions are in the PR's triage summary comments) |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-26 — clarify round 1: 5 question(s) posted (presentation P142-1)
- 2026-12-26 — resumed: clarify round 1 answers. Scope compared with issue #142, the reply and the branch diff (feature artifacts only): unchanged
- 2026-12-26 — clarify round 1: 5 answered, 0 deferred. P142-1 Q1-Q5: A, decided by Copilot under @marvinbuss's standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from his account (https://github.com/PerfectThymeTech/allegro/pull/389#issuecomment-8097499863); not a personal decision by him
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks generated: 7 tasks
- 2026-12-26 — analyze pass 1: 5 findings (F1 MEDIUM, F2 MEDIUM, F3-F5 LOW), 0 accepted; size within limits
- 2026-12-26 — agent decision Q6 (F1, MEDIUM): a tester without the editor role who picks the revision's own voice keeps it as a picked voice — removing the choice, or not asking to restart, would tell them which voice is published
- 2026-12-26 — agent decision Q7 (F2, MEDIUM): only a picked voice is sent; without one the ticket has no voice — otherwise every test would read the catalog and be marked test only
- 2026-12-26 — agent decision Q8 (F3, LOW): T003 and T004 also cover nothing published, and T003 a pick during a text session — both edge cases had no task
- 2026-12-26 — agent decision Q9 (F4, LOW): T004 also updates docs/testing.md and docs/architecture.md — they call the Session tab empty and say that only the console keeps the conversation id
- 2026-12-26 — agent decision Q10 (F5, LOW): the visual check covers the narrow layout too — FR-011 asks for it and no step checked it
- 2026-12-26 — reset from clarify: FR-002 and one edge case changed for Q6
- 2026-12-26 — clarify passed: fresh scan after Q6 found no remaining questions
- 2026-12-26 — plan and tasks rechecked against the changed spec: already updated with Q6 to Q10
- 2026-12-26 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-26 — merged main with #359 (evaluation runs) and compared it with the design: unchanged. Its optional permit field origin follows the same pattern as voice
- 2026-12-26 — approval requested at 85c6a497 (Q11), with the review deferral as a separate decision (Q12)
- 2026-12-26 — approved for implementation from the account of marvinbuss, Q11: approve, at 85c6a497: spec, plan and T001 to T007, with agent decisions Q6 to Q10 (https://github.com/PerfectThymeTech/allegro/pull/389#issuecomment-8097781915). Decided by Copilot under his standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal decision by him. Does not cover merging or switching v2 on
- 2026-12-26 — Q12: A, same comment and same provenance: the security and privacy review and the management page owner review are deferred to issue 299. Both must be finished before v2 is first switched on or used live. If a review objects that a person must decide, its thread is left to marvinbuss
- 2026-12-26 — scope compared before T001 with issue 142, the approval comment, the approved design at 85c6a497 and the branch diff: unchanged. main has nothing new to merge
- 2026-12-26 — implement session: T001 to T007 as far as the time allows, across phases, as asked in the approval comment
- 2026-12-26 — T001 done: tests failed first, then passed. ci.py check passed on the T001 and T002 code. Backend suite run in three shards instead of ci.py test, which takes most of a session: unit 934 and integration 360 passed; the contract and load shard was at 86 percent without a failure at this commit. adapters/identity.py needed no change, the permit model checks the catalog
- 2026-12-26 — T002 done: the two permit vector cases failed first because the model refused the voice; the router cases failed on the missing parameter, not on their own assertions. Then unit and contract tests of management: 2845 passed; 10 failed only because the checkout has no generated web folder, and their four files pass in the prepared workspace (146 passed)
- 2026-12-26 — T003 done: scope unchanged against the issue and the approved design. The unit and browser tests were written together with the code, so they were not seen failing first. Passed: management unit, contract and test page suites (2910, test page file unchanged) and the Test Lab browser suite. The full product test run was not run. Backend shards after T002: 1957 passed.
- 2026-12-26 — T004 done: scope unchanged against the issue and the approved design. The relay test failed first because the id was missing; a wrong filter skipped the new state tests, so those were not seen failing first. Five existing relay tests and the page test expected no conversation message and the old empty tab; the approved contract changes both, so they were updated. Passed: ci.py check, the management unit, contract and test page files, and the Test Lab browser suite alone (41). One run beside ci.py check had a fourth failure, in the browser, whose name was not kept and which did not come back. The full product test run was not run.
- 2026-12-26 — paused after T004: session time budget
- 2026-12-26 — resumed: T005 to T007 and the converge pass in one session, as asked in https://github.com/PerfectThymeTech/allegro/pull/389#issuecomment-8098866852. Issue, approved design and diff compared: scope unchanged. main has no new commits
- 2026-12-26 — T005 done: scope unchanged against the issue and the approved design. The three new tests failed first because no names were sent, then passed. The unit test shows that a tester without the editor role receives no names. Two expectations in the browser journey were wrong and were corrected: the stub routes to either community. Passed: ci.py check, and the Test Lab, test page, thread formatting, session state and frame tests. The full product test run was not run.
- 2026-12-26 — T006 coded, not ticked until the rest of the management suite has run: scope compared with issue, approved design and diff, unchanged. The composer has a round microphone at the left, the placeholder and the key hints; the thread has no frame; avatars and bubbles follow the images. The changed tests failed first for the control order and the avatar. The journey also failed first, but through mistakes in the test itself. Screenshots then showed the frame, the square microphone and a stacked voice label still there, because shared classes won; fixed. One existing test caught Send moving under a double click when a long message shrinks; fixed in the layout. 195 affected management tests pass and the repository check passes
- 2026-12-26 — T006 done: scope unchanged against the issue, the approved design and the full diff. All 3864 management tests passed on this code, run in parts instead of as one command: unit and contract 2863, integration with theme, frame, overview and status page 704, controls, display, channels, settings and recording playback 128, editor, drafts, releases, shell and studio 51, Test Lab, formatting and test page 118. The product check passed. Backend code is unchanged since T001 and its 1957 tests passed after T002.
- 2026-12-26 — T007 started, not ticked. Merged main with the Agent Studio toolbar of issue 151 without conflicts; it changes no backend file. On the merge: 2928 management unit and contract tests passed. The product check hit my time limit in its last step, the tools tests, without a failure up to there. Backend rerun in four parts: 1396 passed in three parts, the fourth was stopped unfinished without a failure up to there. Not run on the merge: management integration and browser tests. Step 7 done before the merge: compared with the images in dark and light at 1440 and in dark at 320 pixels, no sideways scrolling at either width in both themes. Step 8 holds: the shell default is legacy in settings and Terraform, no environment or image selects v2, and the page used today sends no voice. Still to do: step 1 on the merged code, then the tick.
- 2026-12-26 — paused after T006: session time budget
- 2026-12-26 — resumed: T007, step 1 on the merged code. Scope compared again: issue text, approved design and full diff are unchanged in scope
- 2026-12-26 — implement session: T007 to T007 (Phase 4: Look and proof)
- 2026-12-26 — T007 done: step 1 on the merged code. The product check passed. All 5891 tests, 1957 backend and 3934 management, were run in 15 groups, four at a time: 5888 passed and 3 failed, all three passed again without that load. Two were backend load tests with time limits, 2.02 seconds against 2 and a latency median of 3.16 against 3; the whole load group passed alone, 29 of 29. The third is the gallery test test_field_text_stays_local_and_inert: the shared text field sometimes holds the end of the filled text twice. Unchanged main shows the same failure under the same load, 1 of 8 against 4 of 8 here, a sample too small to compare rates. The field, its styles, the gallery and the locks are identical to main. So it also happens without this feature. Cause unknown, not fixed here.
- 2026-12-26 — implementation complete
- 2026-12-26 — converge pass 1: initial, full, unsuccessful, next repair. Compared the code at 110dcf71 with base 5f0f07bf and approval 3395b76e: 13 requirements, 15 acceptance scenarios, 6 success criteria, 10 plan decisions, 7 tasks, 10 principles and 6 test groups; nothing omitted. Scope compared again with the issue, the approved design and the full diff: unchanged. One gap, MEDIUM, partial, FR-001, matched to T003: the published revision is read when the page opens, when a new session id appears and after a test, but not when a start begins as the plan asks. A probe on the state class showed the effect: after somebody publishes another voice while the page is open, the button keeps the old one, and picking that old voice sends no voice, so the test would use the new one. The Session tab corrects itself once the session is ready. Fresh local checks on that code: the product check passed; 1957 backend tests passed; of 3934 management tests 3933 passed in the full run beside the product check, and the gallery test test_field_text_stays_local_and_inert failed again as described under T007. Its whole group then passed alone, 78 of 78.
- 2026-12-26 — paused in converge after pass 1: T003 reopened for the missing read before a start; this session already implemented T007, so the repair waits for the next one. It starts with a failing test: a newer publication, then a start with the old voice picked. The browser takes the voice when it asks for the permit, so check that a read at the start is early enough for that pick
- 2026-12-26 — resumed: T003, the missing read of the published revision before a start; then a full converge pass. Merged main with the voice samples of issue 152 and a test fix, without conflicts. Issue text, approved design and full diff compared: scope unchanged
- 2026-12-26 — implement session: T003 to T003 (Phase 1: US1 - Try another voice (P1))
- 2026-12-26 — merge break fixed: the voice samples of pull request 362 gave the shared voice list a new required argument. The Test Lab call did not pass it, so the catalog read failed and Voice stayed disabled; four browser tests showed it. Test Lab now passes no samples. This never reached the pull request
- 2026-12-26 — T003 failure reproduced: test_lab_voice_names_a_newer_publication_once_a_start_begins publishes another voice while the page is open, picks the old one again and starts with the microphone prompt left open. Voice still named the old one, Marin instead of Nuri
- 2026-12-26 — T003 done: Test Lab reads the published revision and the catalog again when a start begins. The unchanged test passes, with all 43 Test Lab browser tests, 266 selected test page and unit tests and the product check. Scope compared again with the issue, approved design and full diff: unchanged. The browser takes the pick at the click, so an old voice of the revision picked just before a start follows the newer publication, and Voice then names it
- 2026-12-26 — implementation complete
