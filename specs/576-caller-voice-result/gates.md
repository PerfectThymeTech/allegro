---
feature: 576-caller-voice-result
issue: 576
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 576-caller-voice-result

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

- 2026-12-30 — clarify passed after 0 round(s): the full scan found no open choice. Issue 576 decides both regular endings, the failures that stay and the place of the test. To be confirmed with the approval: the result also stays when the goodbye is too slow or the runtime is shut down during it, and an unexpected error while the voice session is closed stays a failure
- 2026-12-30 — plan and tasks written: two tasks. The planned fix was tried in a scratch copy outside the repository. research.md has the results and what the trial did not cover
- 2026-12-30 — analyze passed after 1 pass(es): no open finding, 2 tasks, all requirements covered. One LOW gap was fixed in research.md: the error while the voice session is closed has now been tried. Waiting for approval
- 2026-12-30 — asked for the implementation approval in questions.md
- 2026-12-30 — approved for implementation by @marvinbuss: Q1 A for the design at 94527a9, https://github.com/PerfectThymeTech/allegro/pull/579#issuecomment-8205308800
- 2026-12-30 — scope reassessed before T001: main merged with 575, which changes a load test and docs/capacity.md only. The issue, the approved design and the caller's side in the code are the same as at the approval. Scope unchanged
- 2026-12-30 — reproduction {"requirement":"specs/363-voice-callers/contracts/caller-voice.md#ws-v1evaluationcaller-voice-runtime","test":"code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_regular_ending_stays_when_the_console_is_gone_before_ended","revision":"snapshot:fbe680bc516a429af4be3c9f86d50fe19610d280f63739577c25faa4284057e5","expected":"When the console ended the call with stop or the time limit was reached, the event of the caller's side is success with the reason stopped or time_limit, also if the connection is gone before ended was sent. Every other ending stays a failure.","actual":"In both cases, stop and the time limit, the event of the caller's side is failure with the reason failed, because the goodbye to the closed connection replaced the result.","result":"fail"}
- 2026-12-30 — The evidence check needs the failure and the pass on the same test file, but T002 asks for the edge cases in the commit of the fix. So the edge cases are committed directly before the fix instead. Only the order of the commits differs from the approved task: the code, the tests and the joint push are the same
- 2026-12-30 — reproduction {"requirement":"specs/363-voice-callers/contracts/caller-voice.md#ws-v1evaluationcaller-voice-runtime","test":"code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_regular_ending_stays_when_the_console_is_gone_before_ended","revision":"snapshot:0f5f4ce7b542ff7800632db69bc725c7d0570d9d1f1daaebd1e89913e67d7fa1","expected":"When the console ended the call with stop or the time limit was reached, the event of the caller's side is success with the reason stopped or time_limit, also if the connection is gone before ended was sent. Every other ending stays a failure.","actual":"In both cases, stop and the time limit, the event of the caller's side is failure with the reason failed, because the goodbye to the closed connection replaced the result.","result":"fail"}
- 2026-12-30 — The final test file against the source without the fix: 5 failed, 17 passed. Both regression cases fail with failure and failed, both cases of the slow goodbye close with 4502, and the case of the runtime shutdown gives disconnected
- 2026-12-30 — regression {"requirement":"specs/363-voice-callers/contracts/caller-voice.md#ws-v1evaluationcaller-voice-runtime","test":"code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_regular_ending_stays_when_the_console_is_gone_before_ended","revision":"snapshot:843e7d9c6790b122147132fe0775c350a6fe59c60f2f91d4e6d0e2a0c9dd1c72","expected":"When the console ended the call with stop or the time limit was reached, the event of the caller's side is success with the reason stopped or time_limit, also if the connection is gone before ended was sent. Every other ending stays a failure.","actual":"When the console ended the call with stop or the time limit was reached, the event of the caller's side is success with the reason stopped or time_limit, also if the connection is gone before ended was sent. Every other ending stays a failure.","result":"pass"}
- 2026-12-30 — T002 checks on the final code: both regression cases and all edge cases pass, 22 passes in the test file, also in 16 repeats with 6 running at once. The quick check is green. Removing the guard of the cancellation or of the close makes the matching tests fail
- 2026-12-30 — scope reassessed after T002 and before converge: against main the diff changes the planned source file, the planned test file and this feature directory. Issue 576 and the approved design are unchanged. Scope unchanged
- 2026-12-30 — implementation complete
