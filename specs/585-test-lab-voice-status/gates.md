---
feature: 585-test-lab-voice-status
issue: 585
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
converge: in-progress
converge_passes: 1
converge_gap_passes: 1
updated: 2026-12-30
---

# Gate ledger: 585-test-lab-voice-status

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

- 2026-12-30 — Specified the voice status of Test Lab for issue 585. The page is not told when a request starts or ends, so the issue's request-handed-over signal is missing.
- 2026-12-30 — agent decision (visual): three small level bars and the status word in the place of the old text, because the word alone cannot show that the microphone picks up sound
- 2026-12-30 — clarify round 1: 4 question(s) posted
- 2026-12-30 — clarify round 1: 4 answered, 0 deferred (https://github.com/PerfectThymeTech/allegro/pull/591#issuecomment-8206855405)
- 2026-12-30 — agent decision Q5: Listening is announced when the microphone goes on, also during a request — Q4 ties the announcement to the microphone, and the tester cannot hear whether it is on
- 2026-12-30 — scope comparison on resume: issue 585 unchanged, one human reply. The interface impact is now yes because of Q1. The repair cites FR-004 of issue 132 and goes beyond it.
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — clarify reopened before planning: the voice sound is sent for the whole call, silence included, so a pause between words would end Speaking
- 2026-12-30 — agent decision Q6: Speaking stays for up to 600 ms after the last audible sound — otherwise the status flickers at every pause in a sentence
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created: 5 tasks, the first one is the failing browser test
- 2026-12-30 — analyze pass 1 at commit f7bbec5: 6 findings, 4 MEDIUM and 2 LOW, none higher. A second agent checked the design against the code. It rated the race around a second request HIGH. Reading the code shows that the flag stays right, so it is LOW. Clarify and later gates reopened, because one fix changes the spec.
- 2026-12-30 — agent decision Q7 (F6, LOW): the bars move for three rounds in Checking and Speaking, then rest — longer motion needs a way to stop it, and the seconds show that the call goes on
- 2026-12-30 — agent decision Q8 (F2, MEDIUM): Checking stays for up to 600 ms after the end of a request — the end can reach the page before the answer is heard, and Listening would flash
- 2026-12-30 — agent decision Q9 (F1 LOW, F3 F4 F5 MEDIUM): the plan and tasks name and test the event check of the runtime, the existing writes to the status text, the reset at every end and a second request that is over at once — each gap would break a call or the status
- 2026-12-30 — clarify passed after 1 round(s); fresh scan of the changed spec found no remaining questions. Plan and tasks brought in line with it.
- 2026-12-30 — analyze pass 2 at commit e41720a: 3 findings, all MEDIUM (F7 to F9). The logic of the start and end flag was checked again and holds.
- 2026-12-30 — agent decision Q10 (F7 F8 F9, MEDIUM): a stopped call needs no end of its request, the diagram gets conditions that exclude each other, and the browser test also checks storage and console — each document now says what the design already means
- 2026-12-30 — analyze passed after 3 pass(es); waiting for approval. Pass 3 read the design at commit 7a7d6b2 and found nothing. The approval question is Q11.
- 2026-12-30 — human replacement of agent decision Q8 by marvinbuss, for the design at d2dce71: Checking stays for up to 1.5 seconds after the end of a request instead of 600 ms, and still ends as soon as someone speaks. The answer was heard 0.4 to 1.3 seconds after the end in the calls of run 20 and 21. The agent entry of Q8 is superseded. https://github.com/PerfectThymeTech/allegro/pull/591#issuecomment-8207426497
- 2026-12-30 — scope comparison on resume: the issue is unchanged, main has no new commits, no code has changed, and the design differs from the approved d2dce71 only in the time of Q8 that marvinbuss named. Track stays standard with the same evidence
- 2026-12-30 — clarify rescan after the Q8 change: every category clear, no new question
- 2026-12-30 — analyze pass 4 on the changed design: spec, plan, tasks, data, contract, research and quickstart agree on 1.5 seconds and on the earlier end when someone speaks, all 12 requirements have a task, no findings. Size: 5 tasks, largest phase 4, nothing exceeded
- 2026-12-30 — implementation approved by marvinbuss for the design at d2dce71, including Q5, Q6, Q7, Q9 and Q10, with the one change to Q8 that he worded himself. The approved text is that design plus this change and nothing else. https://github.com/PerfectThymeTech/allegro/pull/591#issuecomment-8207426497
- 2026-12-30 — scope comparison before T001: issue, approved design with the Q8 change and diff agree. Only the new browser test is added. Track and evidence unchanged
- 2026-12-30 — reproduction {"requirement":"specs/132-test-lab-conversation/spec.md#FR-004","test":"code/management/tests/browser/test_lab_voice_status.py::test_the_voice_status_follows_the_call","revision":"snapshot:b9c647e69d319b52326b91e6b756ee23b8dfa2bebd4b789170ed6857b748a879","expected":"During a voice test, one small status next to the microphone says Listening, Hearing you, Checking, Speaking or Muted, whichever is true now.","actual":"The caller speaks, but the text is still \"Listening\u2026 speak now\" instead of \"Hearing you\".","result":"fail"}
- 2026-12-30 — regression {"requirement":"specs/132-test-lab-conversation/spec.md#FR-004","test":"code/management/tests/browser/test_lab_voice_status.py::test_the_voice_status_follows_the_call","revision":"snapshot:d3d1aa5fa53a720caf2feb1ae4c03f3cb98d5a01947b8cbe6776e7325fba6bc9","expected":"During a voice test, one small status next to the microphone says Listening, Hearing you, Checking, Speaking or Muted, whichever is true now.","actual":"The status follows the voice test through all states: Listening, Hearing you, Checking with seconds, Speaking and Muted. All 15 tests pass","result":"pass"}
- 2026-12-30 — T002 checked: the four named test files passed with 177 tests, the new file passed 10 times in a row while other work ran, and the quick check passed
- 2026-12-30 — scope comparison for T003: the issue, the approved design with the 1.5 second change and the full diff including uncommitted work agree. Only the setting and the event of the approved contract were added in the runtime, and the conversation service is untouched. Scope unchanged
- 2026-12-30 — T003 checked: the 434 named tests passed, the 18 new tests passed 10 times in a row while other tests ran, and the quick check passed
- 2026-12-30 — scope comparison for T004: the issue, the approved design and the pushed diff agree. The task only lets the console ask for the event, check it and pass it on. Scope unchanged
- 2026-12-30 — T004 checked: three new expectations failed without the change and pass with it, the 171 named tests passed, and the quick check passed
- 2026-12-30 — scope comparison for T005: the issue, the approved design and the pushed diff agree. The task only adds the three bars next to the word and their tests. Scope unchanged
- 2026-12-30 — T005 checked: the new tests failed without the bars and pass with them, the 114 named tests passed, the 3 new tests passed 10 times in a row while other tests ran, and the quick check passed. The line was also looked at in dark at 320 pixels
- 2026-12-30 — paused after T005: session time budget
- 2026-12-30 — resumed: the intermittent test failure, then the final evidence and converge (https://github.com/PerfectThymeTech/allegro/pull/591#issuecomment-8208608555)
- 2026-12-30 — scope comparison on resume: issue 585 and the approved design with the 1.5 second change are unchanged, main brought only issue 576, and the new diff is one measurement in a test and its row in the test guide. Scope, track and evidence unchanged
- 2026-12-30 — file of the bar tests: they are in test_lab_voice_bars.py and not in the file that T005 names, because the reproduction holds only while that file stays unchanged. The cases are those of T005
- 2026-12-30 — intermittent failure, missing from the T005 entry: one of six runs of the two voice files had failed at the end of that session. Repeated with kept output, 2 of 13 runs failed, both with 5 runs at the same time, in the test that the line keeps its place
- 2026-12-30 — cause: the test measured places on the whole page. About 20 ms after Listening appears, the notes under the revision and voice choices that the session is starting go away, and the page below moves up by 132 pixels. Under load the test measured before that. The status line moves nothing, so the page is unchanged
- 2026-12-30 — fix: the test measures inside the composer, and its height. With a forced jump of the page above, the old measurement fails and the new one passes. The new one still fails when the line grows or disappears. No time limit and no extra try was added. Afterwards 20 of 20 runs passed, always 5 at the same time, and the quick check passed
- 2026-12-30 — regression run on the final code: the first test passes alone, and all 114 tests of the two voice files and the Test Lab page pass. The next record repeats the expected outcome word for word, because the check reads it so. The record of T002 used its own words
- 2026-12-30 — regression {"requirement":"specs/132-test-lab-conversation/spec.md#FR-004","test":"code/management/tests/browser/test_lab_voice_status.py::test_the_voice_status_follows_the_call","revision":"snapshot:1b1aad5bb4ac4b26946e5928c44de72be897bd4d2eeb4fec51ca6fd4b6a4df9d","expected":"During a voice test, one small status next to the microphone says Listening, Hearing you, Checking, Speaking or Muted, whichever is true now.","actual":"During a voice test, one small status next to the microphone says Listening, Hearing you, Checking, Speaking or Muted, whichever is true now.","result":"pass"}
- 2026-12-30 — implementation complete
- 2026-12-30 — scope comparison before converge: the issue, the approved design with the 1.5 second change and the full diff agree. No code outside the design. Scope, track and evidence unchanged
- 2026-12-30 — converge pass 1 at commit 6ec5363, first and full comparison of 59 keys with code and tests: one gap, next repair. FR-012, MEDIUM: every test of the new event has a stand-in on one side. The tests in code/e2e run the console without v2, so its new setting never reaches the real runtime there. Everything else is met. Project checks were still queued: https://github.com/PerfectThymeTech/allegro/actions/runs/52673821399
- 2026-12-30 — scope comparison for T006: a test for the approved contract between both apps, without a change of product code. Scope, track and evidence unchanged
- 2026-12-30 — T006 checked: the new test passes and fails without either side, that is when the console does not ask and when the runtime sends no end. All 25 tests of code/e2e and the quick check passed, and the new test passed 20 times with 5 runs at the same time. Before that the installed copies of both apps in code/e2e were renewed, because one was older than the last merge
- 2026-12-30 — regression run after T006: all 18 tests of the two voice files passed
- 2026-12-30 — regression {"requirement":"specs/132-test-lab-conversation/spec.md#FR-004","test":"code/management/tests/browser/test_lab_voice_status.py::test_the_voice_status_follows_the_call","revision":"snapshot:0ac900e9f9cba884580bf8e0bf334da0961f02d10a9bc9fd03553ec0e9b76ba5","expected":"During a voice test, one small status next to the microphone says Listening, Hearing you, Checking, Speaking or Muted, whichever is true now.","actual":"During a voice test, one small status next to the microphone says Listening, Hearing you, Checking, Speaking or Muted, whichever is true now.","result":"pass"}
- 2026-12-30 — implementation complete again, with T006
- 2026-12-30 — scope comparison after T006: the issue, the approved design with the 1.5 second change and the full diff agree. The change since pass 1 is one test, its helpers and two lines of the test guide, and it closes the gap of FR-012. No product code changed
- 2026-12-30 — paused in converge after pass 1: Project checks were not finished, and the final full pass needs them. No other work is open
