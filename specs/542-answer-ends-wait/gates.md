---
feature: 542-answer-ends-wait
issue: 542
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
updated: 2026-12-29
---

# Gate ledger: 542-answer-ends-wait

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

- 2026-12-29 — probe on 714a091f with the test doubles: the answer waits for a fresh remark, not for a progress report, and not for any remark after a completed report
- 2026-12-29 — clarify round 1: 3 questions posted
- 2026-12-29 — clarify round 1: 3 answered, 0 deferred, all with option A, plus four decisions on the lost answer, in https://github.com/PerfectThymeTech/allegro/pull/546#issuecomment-8179923198
- 2026-12-29 — agent decision Q4 (sending again): the answer is sent again once neither side is speaking, not only the caller — the voice model often reacts to the caller first and drops what arrives while it starts to speak
- 2026-12-29 — agent decision Q5 (own words when the answer is ready): the answer waits for their end like for a remark, within the same limit — otherwise these words would count as the answer
- 2026-12-29 — agent decision Q6 (since the request): counted from the moment the request reaches the application, and the last of the own words before the first remark counts — earlier words can belong to the previous answer
- 2026-12-29 — agent decision Q7 (failure sentence): it is also sent again once when nobody heard it, following Q3 — the caller would wait in the same way
- 2026-12-29 — clarify passed after 1 round; fresh scan of the updated spec found no remaining questions
- 2026-12-29 — clarify reopened before planning: reading the code showed a second fixed sentence that can be lost and words that come just before the request
- 2026-12-29 — agent decision Q6 (since the request), replaces the earlier one: counted from the end of the words of the caller, and the first remark never comes earlier than today — the voice model often says its first words just before the request reaches the application
- 2026-12-29 — plan created
- 2026-12-29 — agent decision Q8 (unclear request): the fixed sentence that asks the caller to clarify follows the same rules as the failure sentence — it is the answer to a vague request and can be lost in the same way
- 2026-12-29 — clarify passed after 1 round; fresh scan of the updated spec found no remaining questions
- 2026-12-29 — tasks created
- 2026-12-29 — agent decision Q9 (A1, LOW): the guide for the verification names both test files — the tests of the later tasks are in a second file
- 2026-12-29 — agent decision Q10 (A2, LOW): the spec lists the agent decisions Q4 to Q8 in its session — a reader finds them without the ledger
- 2026-12-29 — analyze passed after 2 passes: 2 LOW findings fixed, none open; waiting for approval
- 2026-12-29 — approval conditions of the maintainer checked: 4 tasks, no new setting, route, stored field or model call, changes only in the runtime with its tests and documentation, and no finding that needs a decision
- 2026-12-29 — approved for implementation by marvinbuss, in advance and with the conditions above, including the agent decisions Q4 to Q10: https://github.com/PerfectThymeTech/allegro/pull/546#issuecomment-8179923198
- 2026-12-29 — scope compared before T001: the issue with its second case, the comment of the maintainer, the approved design and the diff agree; nothing is implemented yet
- 2026-12-29 — reproduction {"requirement":"specs/008-allegro-platform-hardening/contracts/voice-session.md#wait-sequence","test":"code/backend/tests/integration/test_voice_wait_feedback.py::test_an_answer_lost_to_the_caller_is_sent_again_once","revision":"snapshot:9fa1ca2805524e8ea8cde5da99f9ffcea69b77c93ce264acb9c31088a33ac757","expected":"In a voice call, an answer that the caller did not hear is sent again once, unless a newer request has replaced it. Words about waiting are said before the answer and apart from it. After the answer nothing says that work is still going on, and the quiet update is never spoken.","actual":"The answer was sent only once, although the caller spoke right after it and the voice model said no word of it.","result":"fail"}
- 2026-12-29 — scope compared before the T002 commit: issue, comment of the maintainer, approved design and staged changes agree; the delivery check, its log event, tests and docs only; no setting, route, stored field or model call
- 2026-12-29 — regression {"requirement":"specs/008-allegro-platform-hardening/contracts/voice-session.md#wait-sequence","test":"code/backend/tests/integration/test_voice_wait_feedback.py::test_an_answer_lost_to_the_caller_is_sent_again_once","revision":"snapshot:93741bf17c6774a5b59595217cbdaaeb4840b8e6b83e899a8512a4c463cf96bc","expected":"In a voice call, an answer that the caller did not hear is sent again once, unless a newer request has replaced it. Words about waiting are said before the answer and apart from it. After the answer nothing says that work is still going on, and the quiet update is never spoken.","actual":"In a voice call, an answer that the caller did not hear is sent again once, unless a newer request has replaced it. Words about waiting are said before the answer and apart from it. After the answer nothing says that work is still going on, and the quiet update is never spoken.","result":"pass"}
- 2026-12-29 — T003 scope comparison: the diff keeps to steps 3 to 5 of the plan. It adds no setting, route, stored field or model call and stays inside the runtime. The other tests changed only where they expect the new fixed text before an answer.
- 2026-12-29 — T003 checks: the event order tests passed 10 of 10 times beside other tests, and 5 of them fail when the wait before the answer is taken out. The unit, integration and load files that the change affects pass. In the contract file, the tests about the greeting, the quiet update and progress pass.
- 2026-12-29 — regression {"requirement":"specs/008-allegro-platform-hardening/contracts/voice-session.md#wait-sequence","test":"code/backend/tests/integration/test_voice_wait_feedback.py::test_an_answer_lost_to_the_caller_is_sent_again_once","revision":"snapshot:2af40bf42e3442b3a7d985abe6dc8bf8ec72a6ae4eb8183b08b67464ea779dc7","expected":"In a voice call, an answer that the caller did not hear is sent again once, unless a newer request has replaced it. Words about waiting are said before the answer and apart from it. After the answer nothing says that work is still going on, and the quiet update is never spoken.","actual":"In a voice call, an answer that the caller did not hear is sent again once, unless a newer request has replaced it. Words about waiting are said before the answer and apart from it. After the answer nothing says that work is still going on, and the quiet update is never spoken.","result":"pass"}
- 2026-12-29 — T004 scope comparison: the diff keeps to step 6 of the plan and its documentation. Agent decision about a detail: when the transcript of the request comes only after the delegation, earlier words of the voice model do not count, because they can belong to the answer before it. The first remark then comes at 2.5 seconds as today.
- 2026-12-29 — T004 checks: three new cases failed before the change. All unit and integration tests pass, and the time-dependent tests passed 10 of 10 times beside other tests.
- 2026-12-29 — T004 stays open for one step: the quick check stopped at the Terraform hook because the ledger was edited while it ran. Lint, format, types and the Terraform tests themselves passed, but the later steps of the check did not run. Run the check again without other edits, then tick T004.
- 2026-12-29 — paused after T003, with the code, tests and documentation of T004 pushed: session time budget
- 2026-12-29 — resumed: the quick check of T004, then convergence. Scope comparison: the issue with its second case, the approved spec, plan and tasks and the full diff agree. No requirement or impact is new, and the approval stands.
- 2026-12-29 — T004 checked: ci.py check passed on the pushed T004 code, all steps including the Terraform checks and the secret scan, 1675 tests passed and 12 skipped
- 2026-12-29 — implementation complete: T001 to T004 done, converge pass follows
- 2026-12-29 — converge pass 1, full, all 58 keys compared on the T004 code with the approved design: the code and the docs match the spec and the plan. Three gaps, all missing tests of T002, medium: no test fails if a lost answer is sent again while the call ends (FR-003), after the time limit of the work (FR-002), or if a later part follows a lost first part or the whole answer is not recorded as not delivered (FR-004). Next repair: T002 reopened, no new task. Scope compared again with the issue, the approval and the diff: unchanged
- 2026-12-29 — T002 repaired in commit bee2344: three tests for a lost answer while the call ends, after the time limit of the work and with several parts. Each one failed when its rule was taken out of the code and passes on the real code. The check of T002 passed: 2005 integration, unit and voice contract tests, then ci.py check with 1675 passed and 12 skipped
- 2026-12-29 — regression {"requirement": "specs/008-allegro-platform-hardening/contracts/voice-session.md#wait-sequence", "test": "code/backend/tests/integration/test_voice_wait_feedback.py::test_an_answer_lost_to_the_caller_is_sent_again_once", "revision": "commit:7bc2c9695e800eb4d2c0813f5440a166ee32b075", "expected": "In a voice call, an answer that the caller did not hear is sent again once, unless a newer request has replaced it. Words about waiting are said before the answer and apart from it. After the answer nothing says that work is still going on, and the quiet update is never spoken.", "actual": "In a voice call, an answer that the caller did not hear is sent again once, unless a newer request has replaced it. Words about waiting are said before the answer and apart from it. After the answer nothing says that work is still going on, and the quiet update is never spoken.", "result": "pass"}
