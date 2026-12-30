---
feature: 621-signin-secret-expiry
issue: 621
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

# Gate ledger: 621-signin-secret-expiry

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

- 2026-12-30 — agent decision (visual): nothing visible changes in the console and no diagram is needed
- 2026-12-30 — scope: the cited contract line is not an approved spec, so the change gets standard evidence
- 2026-12-30 — clarify round 1: 2 question(s) posted
- 2026-12-30 — scope compared on resume: issue 621 is unchanged, only feature documents changed so far, and main has nothing that conflicts or changes the scope
- 2026-12-30 — clarify round 1: 2 answered, 0 deferred
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated; two tasks, because the evidence rules for a repair require a reproducer that names a separate fix task
- 2026-12-30 — agent decision Q3 (F1, LOW): also test a secret without an end date next to one with a date (quickstart, used by T001) — the plan promises this result and no case tested it
- 2026-12-30 — quickstart updated for Q3; analyze pass 1 found 1 finding, F1, fixed
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approval requested as Q4 for the design at commit 9c759de
- 2026-12-30 — correction: analyze pass 1 found 2 findings, not 1; F2 was neither fixed nor logged, so analyze is reopened
- 2026-12-30 — agent decision Q5 (F2, LOW): T002 also runs the documentation check of CI — it changes the runbook, and its checks left that one out
- 2026-12-30 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-30 — approval request Q4 updated to the design at commit 81bbf48
- 2026-12-30 — approved for implementation by @marvinbuss
- 2026-12-30 — scope compared before implementation: issue 621 and the contract line are unchanged, the design is the approved one at commit 81bbf48, and only feature documents differ from main
- 2026-12-30 — reproduction {"requirement":"specs/004-int-environment-setup/contracts/tooling-and-workflows.md#L84","test":"code/tools/tests/test_check_environment.py::test_the_sign_in_secret_needs_more_than_14_days","revision":"snapshot:2562c8d0a573d22642b2ec423d4a4c379336df08b92817ae652434a257deb6a0","expected":"The check after a deployment fails when the console's sign-in secret has 14 days or fewer left, and passes when it has more.","actual":"The check passes with a sign-in secret that ends in 10 days, and also with one that has already ended.","result":"fail"}
- 2026-12-30 — scope compared before T002: the change stays in the check, its tests and one runbook entry, as approved
- 2026-12-30 — regression {"requirement":"specs/004-int-environment-setup/contracts/tooling-and-workflows.md#L84","test":"code/tools/tests/test_check_environment.py::test_the_sign_in_secret_needs_more_than_14_days","revision":"snapshot:7de890ad4f5171e97f1e3f3e6f2d9945ba13edd6f8670717f7fd01bea2a0c846","expected":"The check after a deployment fails when the console's sign-in secret has 14 days or fewer left, and passes when it has more.","actual":"The check after a deployment fails when the console's sign-in secret has 14 days or fewer left, and passes when it has more.","result":"pass"}
- 2026-12-30 — T002: 221 tests of the check pass, the new test passed 10 times in a row beside other tests, the quick check passed with 1902 tests, the documentation check passed, and the runbook entry has the four points of the plan
- 2026-12-30 — implementation complete
- 2026-12-30 — converge pass 1 (full, code at a5f9aef1): 29 keys compared, 1 gap, next is repair; FR-002 (HIGH, partial): when Entra does not answer in time, the whole check stops without its report instead of failing with the message; T003 appended
- 2026-12-30 — scope compared before T003: issue 621 and the approved design are unchanged; the task completes FR-002 in the same function and its tests, so the approval stays valid
- 2026-12-30 — T003 added a test to the test file of the reproduction, so the gate no longer accepts the earlier runs; both ran again with the final file: the 9 cases of T001 that expect a failure fail on the check without the fix, and all cases pass with it
- 2026-12-30 — reproduction {"requirement":"specs/004-int-environment-setup/contracts/tooling-and-workflows.md#L84","test":"code/tools/tests/test_check_environment.py::test_the_sign_in_secret_needs_more_than_14_days","revision":"snapshot:e36b38b5a1a9be4b5ef4c744d24a653e10add76e658fd7e975cbf94b0a39279b","expected":"The check after a deployment fails when the console's sign-in secret has 14 days or fewer left, and passes when it has more.","actual":"The check passes with a sign-in secret that ends in 10 days, and also with one that has already ended.","result":"fail"}
- 2026-12-30 — regression {"requirement":"specs/004-int-environment-setup/contracts/tooling-and-workflows.md#L84","test":"code/tools/tests/test_check_environment.py::test_the_sign_in_secret_needs_more_than_14_days","revision":"snapshot:b64829b3ab23806357503abbd6601d5961006695681b5abe9b32cd7b882364e7","expected":"The check after a deployment fails when the console's sign-in secret has 14 days or fewer left, and passes when it has more.","actual":"The check after a deployment fails when the console's sign-in secret has 14 days or fewer left, and passes when it has more.","result":"pass"}
- 2026-12-30 — T003: the new test failed because the time limit error stopped the whole check, and passes with the fix; 222 tests of the check pass and the quick check passed with 1903 tests
- 2026-12-30 — implementation complete again after T003
