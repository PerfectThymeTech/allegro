---
feature: 577-question-reopens
issue: 577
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

# Gate ledger: 577-question-reopens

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

- 2026-12-30 — agent decision (visual): no visible change, existing questions reused, because the repair only removes a question that nobody asked for
- 2026-12-30 — reproduction in the browser: after a reload and after another page, the question before a run on Quality and the questions before a cancel on Quality and Simulated callers were open again, in all 6 cases
- 2026-12-30 — trial of a repair for Quality, discarded: both questions there were closed after a reload and after another page; Simulated callers was not changed and kept its question
- 2026-12-30 — clarify round 1: 1 question(s) posted as C577-1
- 2026-12-30 — scope comparison on resume: issue, linked specs 549, 169 and 167, artifacts and diff compared; the answer to Q1 adds the question before a cancel on both pages; still a repair, no other impact
- 2026-12-30 — clarify round 1: 1 answered, 0 deferred; Q1 is A, by marvinbuss in comment 8204969257 on pull request 578
- 2026-12-30 — agent decision Q2 (visual): the old question may be seen for a moment while the page loads, because it closes by itself and hiding it earlier would change how every one of these questions opens
- 2026-12-30 — design trial, discarded: the three tests failed without the repair and passed with it; the question was closed in 12 of 12 full page loads and 6 of 6 visits within the app; it was visible for 0.13 to 0.20 seconds, and the focus was then on the run button
- 2026-12-30 — design trial, second finding: without its own reset the list of problems from a refused start stays for the next visit, so the repair clears it too; all 17 browser tests of both pages passed with the repair
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan done: existing events close the questions in the load event of both pages; one test for each question
- 2026-12-30 — tasks done: 2 tasks, the first writes the three failing tests
- 2026-12-30 — analyze pass 1: 4 of 4 requirements and both success criteria have a task and a test, and the constitution holds; one low finding, the trial table did not say that full page loads of Simulated callers used the other order of the two load events; corrected in the plan
- 2026-12-30 — analyze pass 2: full rescan of the spec, plan, tasks, code and constitution found nothing open; 2 tasks in one phase, within the size limit
- 2026-12-30 — approval requested as Q3 for the design commit, with the one agent decision; nothing is implemented yet
- 2026-12-30 — approved for implementation by @marvinbuss
- 2026-12-30 — approval source: comment 8205481944 on pull request 578, for the design at e92eedc9, including the decision about the short moment
- 2026-12-30 — scope comparison before the tasks: issue, approved design and diff compared; design unchanged since e92eedc9, no new impact
- 2026-12-30 — reproduction {"requirement":"specs/549-record-simulated-calls/spec.md#FR-001","test":"code/management/tests/unit/test_quality_state.py::test_the_choice_to_record_is_off_each_time_the_question_opens","revision":"snapshot:c65dabbe11c240f3c1258bd3ac2e63e5d548386c1c5943cb395ad56b4cd1184c","expected":"After somebody leaves or reloads Quality while the question before a run is open, the next visit shows no question, and the next one asked for has the numbers of now and Record the calls off.","actual":"After a new visit the question before a run was still open, with the problem of before.","result":"fail"}
- 2026-12-30 — T001: the two unit tests of Quality and the browser test of Simulated callers in both rows failed, each because the question was still open; the other 33 unit tests and the quick check passed
- 2026-12-30 — scope comparison before T002: issue, approved design and diff compared; design unchanged since e92eedc9, no new impact; the pushed commit of T001 has no line that refers to the issue, because two git commands ran at once
- 2026-12-30 — regression {"requirement":"specs/549-record-simulated-calls/spec.md#FR-001","test":"code/management/tests/unit/test_quality_state.py::test_the_choice_to_record_is_off_each_time_the_question_opens","revision":"snapshot:5957d4729a73c60afb523092a5ac3286036d55f67537ead7b02f1d0da1cd06d6","expected":"After somebody leaves or reloads Quality while the question before a run is open, the next visit shows no question, and the next one asked for has the numbers of now and Record the calls off.","actual":"After somebody leaves or reloads Quality while the question before a run is open, the next visit shows no question, and the next one asked for has the numbers of now and Record the calls off.","result":"pass"}
- 2026-12-30 — T002: all 35 unit tests of Quality and all 17 browser tests of both pages passed on the final code; the browser test of Simulated callers had passed 10 of 10 times in repeated runs, 4 of them beside other tests; the quick check passed
- 2026-12-30 — T002, first quick check: the type check refused the two calls without their argument, so the argument is now given; the behavior is the same
- 2026-12-30 — T002 by hand, in the browser: each of the three questions was closed in 6 of 6 visits, after a reload, a new address and back and forward; the run went on, and Record the calls was off each time
- 2026-12-30 — found beside the repair, not changed: when a start is refused only after a new visit has begun, its problems still appear on the page, and a question asked for again meanwhile closes; the code before the repair does the same, and no requirement here covers it
- 2026-12-30 — scope comparison after the last task: issue, approved design and final diff compared; spec and plan unchanged since e92eedc9, tasks changed only in their checkboxes, no new impact
- 2026-12-30 — implementation complete
- 2026-12-30 — scope comparison for converge pass 1: issue, approved design and final diff compared; design unchanged since e92eedc9, no new impact; main has not moved
- 2026-12-30 — converge comparison for pass 1 not counted yet: all 29 keys of the spec, plan, tasks, constitution and tests compared with the code at 85f1d72, no gap found; four jobs of the CI run for that commit were still running, so the proof of the full suite is missing
- 2026-12-30 — paused in converge after pass 0: session time budget
