---
feature: 570-save-after-stay
issue: 570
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
updated: 2026-12-29
---

# Gate ledger: 570-save-after-stay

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

- 2026-12-29 — agent decision (visual): no visible change, existing question reused, because the repair only removes a surplus question and an error page
- 2026-12-29 — reproduction: 171 tries of the test steps, 114 on Judges and 57 on the configuration page of today; no timeout at the save button; 4 tries on Judges failed one step later with the error page; forced without load in 10 of 10 tries
- 2026-12-29 — clarify round 1: 2 question(s) posted as C570-1
- 2026-12-29 — scope comparison on resume: issue, linked specs 131 and 140 and the diff compared; repair of one documented requirement as before, no new impact
- 2026-12-29 — clarify round 1: 2 answered, 0 deferred
- 2026-12-29 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-29 — design trial, discarded: with the repair 40 of 40 tries with stay and 20 of 20 with leave were right on both pages; without it 20 of 20 and 13 of 13 failed
- 2026-12-29 — failure text trial: the summary of CI showed six different lines for two pages and three button states
- 2026-12-29 — analyze pass 1: 2 LOW wording findings, a story label on T003 and a retired principle in the plan, corrected by the agent as mechanical fixes
- 2026-12-29 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-29 — approved for implementation by @marvinbuss
- 2026-12-29 — approval source: comment 8200193384 on pull request 571, for the design at 5fcf8098, including the visual decision
- 2026-12-29 — scope comparison before the tasks: issue, approved design and diff compared; design unchanged since 5fcf8098, no new impact
- 2026-12-29 — reproduction {"requirement":"specs/131-judges-library-editor/spec.md#FR-011","test":"code/management/tests/browser/test_judges.py::test_an_answer_during_the_question_does_not_ask_again_or_break_the_page","revision":"snapshot:9d34b22c3013cc3a0a1a528c7b82e2f211a4e2460fc3de245fb25937d085b1f9","expected":"After somebody chooses to stay in the question about unsaved changes, the page asks no second time for the same link, stays usable, and the change can be saved.","actual":"For a typed change the question came a second time; for a save the error page replaced the page.","result":"fail"}
- 2026-12-29 — T001: the new test failed in 20 of 20 runs before the repair, 10 for each row and all for the stated reason, while the quick check ran beside it; the quick check passed
- 2026-12-29 — regression {"requirement":"specs/131-judges-library-editor/spec.md#FR-011","test":"code/management/tests/browser/test_judges.py::test_an_answer_during_the_question_does_not_ask_again_or_break_the_page","revision":"snapshot:b4defe99dd70d4fcc7e994f0247da0466efe29ecb890aa3cc6bad91876641628","expected":"After somebody chooses to stay in the question about unsaved changes, the page asks no second time for the same link, stays usable, and the change can be saved.","actual":"After somebody chooses to stay in the question about unsaved changes, the page asks no second time for the same link, stays usable, and the change can be saved.","result":"pass"}
- 2026-12-29 — T002: with the repair the unchanged test passed in 20 of 20 runs, 10 for each row, while the quick check ran beside it; the quick check passed
- 2026-12-29 — regression {"requirement":"specs/131-judges-library-editor/spec.md#FR-011","test":"code/management/tests/browser/test_judges.py::test_an_answer_during_the_question_does_not_ask_again_or_break_the_page","revision":"snapshot:db71559238215a4374f60074ed89ae13f59172577879af7ebf9fa56e10f7b326","expected":"After somebody chooses to stay in the question about unsaved changes, the page asks no second time for the same link, stays usable, and the change can be saved.","actual":"After somebody chooses to stay in the question about unsaved changes, the page asks no second time for the same link, stays usable, and the change can be saved.","result":"pass"}
- 2026-12-29 — T003: when the click on the save button runs into its time limit, the test now fails on a line of its own for each page and state; with the button hidden, disabled and covered for a moment on both pages the CI summary showed six different lines; time limits and tries are unchanged; all 16 tests of test_judges.py and the quick check passed
- 2026-12-29 — scope comparison after T003: issue, approved design and diff compared; design unchanged since 5fcf8098, no new impact
- 2026-12-29 — reproduction {"requirement":"specs/131-judges-library-editor/spec.md#FR-011","test":"code/management/tests/browser/test_judges.py::test_an_answer_during_the_question_does_not_ask_again_or_break_the_page","revision":"snapshot:912a6450f5bb1674196d089f314b67254439c9e1318d60a4b54e02d437deb89f","expected":"After somebody chooses to stay in the question about unsaved changes, the page asks no second time for the same link, stays usable, and the change can be saved.","actual":"For a typed change the question came a second time; for a save the error page replaced the page.","result":"fail"}
- 2026-12-29 — T003 changed the test file, so the first failure no longer proves the final file; this commit takes the repair out once and the unchanged regression test fails in both rows for the same reasons; the next commit puts the repair back
- 2026-12-29 — regression {"requirement":"specs/131-judges-library-editor/spec.md#FR-011","test":"code/management/tests/browser/test_judges.py::test_an_answer_during_the_question_does_not_ask_again_or_break_the_page","revision":"snapshot:db71559238215a4374f60074ed89ae13f59172577879af7ebf9fa56e10f7b326","expected":"After somebody chooses to stay in the question about unsaved changes, the page asks no second time for the same link, stays usable, and the change can be saved.","actual":"After somebody chooses to stay in the question about unsaved changes, the page asks no second time for the same link, stays usable, and the change can be saved.","result":"pass"}
- 2026-12-29 — T003: with the repair back, the same test passed in 20 of 20 runs, 10 for each row
- 2026-12-29 — T004: all 30 tests of test_judges.py and test_callers.py passed and the regression test passed 20 of 20 runs, 10 for each row; without the checks of pull request 477 the existing test failed on both pages, because the question did not come, and the checks were put back
- 2026-12-29 — T004 by hand with held answers, three times each on Judges and Simulated callers: staying and leaving, each with a typed change and a save; 24 of 24 tries matched the spec, a second link after staying asked once more, and leaving showed no error page; the script was not committed
- 2026-12-29 — scope comparison after the last task: issue, approved design and final diff compared; design unchanged since 5fcf8098, no new impact
- 2026-12-29 — implementation complete
- 2026-12-29 — converge comparison for pass 1 not counted yet: all 35 keys of the spec, plan, tasks, constitution and tests compared with the code at 681227f, no gap found; two jobs of the CI run for that commit were still running, so the proof of the full suite is missing
- 2026-12-29 — paused in converge after pass 0: session time budget
- 2026-12-29 — resumed: converge pass 1
- 2026-12-29 — scope comparison on resume: issue, approved design in the history of the pull request and the full diff compared; spec and plan unchanged since 5fcf8098, tasks changed only in their checkboxes, no new impact; main has not moved
