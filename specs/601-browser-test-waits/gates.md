---
feature: 601-browser-test-waits
issue: 601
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
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 601-browser-test-waits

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

- 2026-12-30 — agent decision (visual): no visual change and no diagram, because only tests change
- 2026-12-30 — measured before any change: with all 4 CPUs busy, 24 of the 59 cases that contain a fixed wait passed in 390 seconds, then the run was cut off by its time limit
- 2026-12-30 — clarify round 1: 3 question(s) posted
- 2026-12-30 — clarify round 1: 3 answered, 0 deferred, in https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216488849. Q1 changes the proof from ten rounds to three
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created: one approach for each of the 21 places, the check, the guide and the proof
- 2026-12-30 — tasks created: 8 tasks, the failing check first and the proof under load last
- 2026-12-30 — analyze pass 1: 3 findings. F1 (MEDIUM): T007 does not name the documentation check. F2 (LOW): the load can end before the third round. F3 (LOW): the plan names no upper limit for the new waits
- 2026-12-30 — agent decision Q4 (F1, MEDIUM): T007 also runs the documentation check — it changes the testing guide, and CI runs this check
- 2026-12-30 — agent decision Q5 (F2, LOW): the load runs until the three rounds have ended — every round needs it
- 2026-12-30 — agent decision Q6 (F3, LOW): the new waits have the limit of the browser assertions, 5 seconds and 15 seconds in CI — the other tests use it already
- 2026-12-30 — plan and tasks updated with the agent decisions of analyze pass 1
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approved for implementation by @marvinbuss at c09f2405, with the agent decisions Q4 to Q6: https://github.com/PerfectThymeTech/allegro/pull/609#issuecomment-8216994625
- 2026-12-30 — scope compared before T001: the issue, the approved design and the branch agree; the only difference from the issue is three rounds instead of ten, as the maintainer decided; no new impact and main has not moved
- 2026-12-30 — reproduction {"requirement":"specs/601-browser-test-waits/spec.md#functional-requirements","test":"code/tools/tests/test_static_checks.py::test_browser_tests_explain_every_fixed_time","revision":"snapshot:4604504aeb7787cd13f753a63799502980fe275fcd5b68bc86d34c09f51d6ae3","expected":"The browser tests that wait for a fixed time today wait for a condition with an upper limit, a later event or a clock that they control, and pass three times in a row with all CPUs busy, with no check weaker and no change to the application.","actual":"The new check fails and names the file and line of exactly the 21 fixed waits of the spec, none of which gives its reason.","result":"fail"}
- 2026-12-30 — T001: the new check lists exactly the 21 fixed waits of the spec with file and line. It is the only failure of the quick check, 1720 tests pass. Scope compared with the issue and the approved design: unchanged.
- 2026-12-30 — T002 done: the three loops use one helper with their old limits, and the voice card test waits for the end of its animations. The helper lives in test_theme.py now, because test_command_palette.py already imports from there; other files still get it from test_command_palette.py. The four files pass with 147 tests, 17 places are left, and in the quick check only the test of T001 fails, as planned.
- 2026-12-30 — T003 done: five command palette tests wait for a later event, and the clean-up test waits longer than the loading takes; each was seen failing once with a temporary fault, passed ten repeats, and the whole file passes with 16 tests; 12 fixed waits are left; the quick check fails only in the test of T001, as planned
- 2026-12-30 — T004 done: the hidden tab test and the old frame test in the live now file and the no access test of the Overview wait for a later event; each was seen failing once with a temporary fault and passed ten repeats; both files pass, with 10 and 9 tests; 8 places are left after this task; the quick check passed on a tree that already held the edits of T005 to T007
- 2026-12-30 — T005 done: the theme tests move the clock of the page and then wait for the answer to a later request; a write and a request that come 400 ms late were each noticed with a temporary fault in six cases; the self-checks passed ten repeats, 90 of 90, and the whole file passes with 102 tests; 5 places are left after this task
- 2026-12-30 — T006 and T007 have started and stay open: the edits of the channels, Studio, Test Lab and inspector tests and the report of sent answers are saved, no fixed wait without a sentence is left, and the quick check passed with 1721 tests before the last edit of the channels test. Each changed test passed once, except the dark case of the channels test: the browser can reuse the audio it holds, so Marin may sound until Quartz starts. That assertion is corrected and has not run since. Open for both tasks: temporary faults, ten repeats, the whole files; for T007 also the testing guide and the regression entry
- 2026-12-30 — paused after T005: session time budget
- 2026-12-30 — resumed: T006. Scope compared: the issue, the approved design and the whole diff agree, only task ticks and the ledger changed since the approval; main has one new commit without a conflict and with the same agent rules, so it is not merged
- 2026-12-30 — T006 done: the channels, Studio and Test Lab tests wait for a later event. Temporary faults made each unwanted thing happen: a sample that starts again and one that is never stopped, a message for a blocked item, and a second session before and after the receipt; the tests failed in every case. The Test Lab test now also counts the starts, because its first two faults had failed at other lines and proved nothing about the count. Ten repeats passed for each test, the three files pass with 170 tests, and the quick check passes with 1721 tests; no fixed wait without a sentence is left
- 2026-12-30 — regression {"requirement":"specs/601-browser-test-waits/spec.md#functional-requirements","test":"code/tools/tests/test_static_checks.py::test_browser_tests_explain_every_fixed_time","revision":"snapshot:5c14e69ad18c430872326249305f258f04a0b5e5b058ed2cd44bfd816030fa47","expected":"The browser tests that wait for a fixed time today wait for a condition with an upper limit, a later event or a clock that they control, and pass three times in a row with all CPUs busy, with no check weaker and no change to the application.","actual":"The check that listed the 21 fixed waits passes: no browser test waits for a fixed time without a sentence that says why.","result":"pass"}
- 2026-12-30 — T007 done: the inspector test waits for the report that the delayed answer was sent and then for two later answers. Without the guard of the application the late answer added a row and the test failed. Ten repeats passed, the whole file passes with 29 tests, the check of T001 passes, the testing guide has the rule, and the quick check with 1721 tests and the documentation check pass
- 2026-12-30 — T008 started, finished files so far: test_test_lab.py, test_overview.py, test_studio.py, test_studio_inspector.py, test_channels_page.py and test_live_now.py each passed three rounds in a row with all four CPUs busy, 22 cases per round together and no failure. Still open: test_command_palette.py with 6 cases and test_theme.py with 32 cases; an unfinished first round of test_command_palette.py was stopped and does not count. The set per file is each test whose own code or helper changed
- 2026-12-30 — paused after six of the eight files of T008: session time budget
- 2026-12-30 — resumed: T008 with test_command_palette.py and test_theme.py. Scope compared: the issue, the approved design and the whole diff agree, only task ticks, the recorded approval and the ledger changed since the approval; main has two new commits without a conflict and with the same agent rules, so it is not merged
- 2026-12-30 — T008 done: test_command_palette.py with 6 cases and test_theme.py with 32 cases each passed three rounds in a row with all four CPUs busy, 70 to 95 seconds per round. With the six earlier files that makes 60 cases per round in eight files and no failure in any counted round. No file of the application is in the diff
- 2026-12-30 — implementation complete. Scope compared with the final diff: the issue, the approved design and the change agree; eight test files, the stand-in server, the static check, the testing guide and this directory changed, nothing else. Only task ticks differ in the approved tasks
