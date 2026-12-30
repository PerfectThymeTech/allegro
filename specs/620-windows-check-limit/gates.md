---
feature: 620-windows-check-limit
issue: 620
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
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 620-windows-check-limit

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

- 2026-12-30 — spec created from issue 620; the three newest relevant Windows runs and the triggers of CI were read
- 2026-12-30 — clarify round 1: 1 question(s) posted
- 2026-12-30 — the spec changes with the answer to Q1: it replaces an older rule about CI on ready
- 2026-12-30 — clarify round 1: 1 answered, 0 deferred
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — checked for the plan: the console tests without a browser pass on Linux in 4:12 minutes without the frontend step
- 2026-12-30 — tasks created or updated
- 2026-12-30 — agent decision Q2 (F1, LOW): also correct the sentence in CHANGELOG.md that says the full suite runs on Windows every night — the change makes it false and no task covered it
- 2026-12-30 — plan and tasks updated for Q2; analyze pass 1 found nothing else
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approval requested as Q3 for the design at 4f926082
- 2026-12-30 — approved for implementation by @marvinbuss
- 2026-12-30 — Q3 answered A for the design at 4f926082, with agent decision Q2: https://github.com/PerfectThymeTech/allegro/pull/629#issuecomment-8219521941
- 2026-12-30 — resumed after approval: issue 620, the approved design and the full diff were compared; scope and design are unchanged, nothing outside the feature directory has changed, main has nothing new
- 2026-12-30 — before T001: scope compared with issue 620 and the approved design, unchanged. Both new expectations fail because of the extra Windows steps; the other 248 static tests pass
- 2026-12-30 — reproduction {"requirement":"docs/testing.md#windows-validation","test":"code/tools/tests/test_static_checks.py::test_windows_validation_is_independent_and_runs_only_what_can_differ","revision":"snapshot:606b064ab5c3fec73dae9ae5dc0e97f38c9a78bedaa6f0e6006a311a9f685d30","expected":"The nightly Windows check runs preparation, the checks and the console tests without a browser, finishes within its limit, and one run started by hand is green.","actual":"The workflow still runs the frontend step, the complete test, the test of the failure handling, the documentation check and the audit.","result":"fail"}
- 2026-12-30 — before T002: scope and approved design unchanged. The workflow now has only the setup, preparation, the checks and the console tests without a browser; the quick check passes with 1720 tests, 12 skipped
- 2026-12-30 — regression {"requirement":"docs/testing.md#windows-validation","test":"code/tools/tests/test_static_checks.py::test_windows_validation_is_independent_and_runs_only_what_can_differ","revision":"snapshot:ee4d070f57ea054a31d2b6abe87e3289da353bee4b2a965ba6497698378165ac","expected":"The nightly Windows check runs preparation, the checks and the console tests without a browser, finishes within its limit, and one run started by hand is green.","actual":"The nightly Windows check runs preparation, the checks and the console tests without a browser, finishes within its limit, and one run started by hand is green.","result":"pass"}
- 2026-12-30 — T003: scope and approved design unchanged. The two trigger tests failed only because of the extra type, and pass after its removal; the quick check passes with 1720 tests, 12 skipped
- 2026-12-30 — the reproduction was repeated, because T003 changes the same test file: with the final tests and the Windows workflow of before T002, the same test fails again for the same reason
- 2026-12-30 — reproduction {"requirement":"docs/testing.md#windows-validation","test":"code/tools/tests/test_static_checks.py::test_windows_validation_is_independent_and_runs_only_what_can_differ","revision":"snapshot:53601af9d6685386f71902de24b971eecde2f7ea8f55766186fa64844abc4136","expected":"The nightly Windows check runs preparation, the checks and the console tests without a browser, finishes within its limit, and one run started by hand is green.","actual":"The workflow still runs the frontend step, the complete test, the test of the failure handling, the documentation check and the audit.","result":"fail"}
- 2026-12-30 — regression {"requirement":"docs/testing.md#windows-validation","test":"code/tools/tests/test_static_checks.py::test_windows_validation_is_independent_and_runs_only_what_can_differ","revision":"snapshot:2d11f6ba6f91e374038b1d90ea7b5bf6dafc8437faaa3be8469a10a267611c97","expected":"The nightly Windows check runs preparation, the checks and the console tests without a browser, finishes within its limit, and one run started by hand is green.","actual":"The nightly Windows check runs preparation, the checks and the console tests without a browser, finishes within its limit, and one run started by hand is green.","result":"pass"}
- 2026-12-30 — T004: scope and approved design unchanged. Four guides corrected. All links in the guides are valid, and the static tests and the quick check pass; the diagrams were not rendered here because the browser is not prepared, so Project checks covers them
- 2026-12-30 — correction: the regression entries above prove only the static test. Their wording comes from the scope and also names a green run started by hand, which has not happened yet. T005 proves it, and the final regression entry follows then
- 2026-12-30 — waiting for the maintainer to start the Windows run on the commit of T004 and to send its link for T005. As the maintainer asked, converge starts only together with T005
- 2026-12-30 — T004 rewrites the chapter of docs/testing.md that spec.md cites as its fixed requirement source, so the scope can no longer be verified. This is a mistake in the approved spec, not in the guides. The source moves to FR-013 of the approved spec 222, which this change does not touch. What is built stays the same, but the gates are reopened and need a new approval
- 2026-12-30 — agent decision Q4 (clarify): cite FR-013 of spec 222 as the requirement source — it is approved, names the nightly Windows check and is not changed here, unlike the chapter cited before
- 2026-12-30 — clarify passed again: a fresh scan found nothing else open. Q1 still applies unchanged
- 2026-12-30 — plan rechecked and unchanged; in the tasks only the cited requirement of T001 and T002 changed
- 2026-12-30 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-30 — approval requested as Q5 for the design at c6242a1b. T001 to T004 are done under the approval Q3. After the new approval, the reproduction and the regression are repeated with the new citation, then T005 and converge follow
- 2026-12-30 — approved for implementation by @marvinbuss
- 2026-12-30 — Q5 answered A for the design at c6242a1b, with agent decisions Q2 and Q4: https://github.com/PerfectThymeTech/allegro/pull/629#issuecomment-8220329547
- 2026-12-30 — resumed after approval: issue 620, the approved design and the full diff were compared; scope and design are unchanged. The one new commit on main causes no conflict and was not merged
- 2026-12-30 — waiting for the result of the Windows run on dfe1e0e5, which the maintainer started: https://github.com/PerfectThymeTech/allegro/actions/runs/52746499240. Then the regression with the new citation, T005 and converge follow
- 2026-12-30 — the failing test was repeated with the new citation at 71763f9b, which has the old Windows workflow and the final test file. The same test passes on the current code; its regression entry waits for the green Windows run, because its wording names that run
- 2026-12-30 — reproduction {"requirement":"specs/222-faster-mermaid-validation/spec.md#FR-013","test":"code/tools/tests/test_static_checks.py::test_windows_validation_is_independent_and_runs_only_what_can_differ","revision":"commit:71763f9bcebf4e5cc6acbbcea894ad5945907309","expected":"The nightly Windows check runs preparation, the checks and the console tests without a browser, finishes within its limit, and one run started by hand is green.","actual":"The workflow still runs the frontend step, the complete test, the test of the failure handling, the documentation check and the audit.","result":"fail"}
- 2026-12-30 — resumed for T005 and converge: issue 620, the approved design and the full diff were compared; scope and design are unchanged, no new impact, evidence stays standard. The one new commit on main causes no conflict and was not merged
- 2026-12-30 — T005: the Windows run started by hand is green for dfe1e0e5, which has the final workflow; later commits change only this feature directory. The job took 19 min 53 s, so it ended 35 minutes before its limit: https://github.com/PerfectThymeTech/allegro/actions/runs/52746499240
- 2026-12-30 — regression {"requirement":"specs/222-faster-mermaid-validation/spec.md#FR-013","test":"code/tools/tests/test_static_checks.py::test_windows_validation_is_independent_and_runs_only_what_can_differ","revision":"snapshot:167e4930accf000f8d326dc01674223ddc77b457c7567df14df73eb57189f2c9","expected":"The nightly Windows check runs preparation, the checks and the console tests without a browser, finishes within its limit, and one run started by hand is green.","actual":"The nightly Windows check runs preparation, the checks and the console tests without a browser, finishes within its limit, and one run started by hand is green.","result":"pass"}
- 2026-12-30 — implementation complete: 5 of 5 tasks
