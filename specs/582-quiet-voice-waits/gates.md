---
feature: 582-quiet-voice-waits
issue: 582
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

# Gate ledger: 582-quiet-voice-waits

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

- 2026-12-30 — clarify round 1: 4 question(s) posted
- 2026-12-30 — clarify round 1: 4 answered, 0 deferred
- 2026-12-30 — agent decision (visual): existing status rows with new words, no mockup and no new diagram — nothing in the layout changes
- 2026-12-30 — agent decision Q5: a remark has started once it was sent to the voice; a planned one never holds back an answer — keeps the order rules of issue 542, without which answers were lost
- 2026-12-30 — agent decision Q6: a pause counts from the last word of the voice — that is the silence the caller hears
- 2026-12-30 — agent decision Q7: at most 6 status lines per request — as many as agents could report until now, and the console has a row limit
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — scope comparison: the answers stay within the issue; standard track, only spec files changed so far
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
- 2026-12-30 — agent decision Q8 (D1, MEDIUM): the configuration guide and the arrow in the architecture diagram change with the first fix — both describe what an agent gets and what the voice speaks
- 2026-12-30 — agent decision Q9 (T1, MEDIUM): the first fix also runs three management test files, and the new times also change and run one load test — they use what these tasks change
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approval question Q10 posted for the design in revision ac3fdbef
- 2026-12-30 — approval: marvinbuss approved the spec, plan and tasks with Q10 in https://github.com/PerfectThymeTech/allegro/pull/590#issuecomment-8207371856, including decisions Q5 to Q9; all four tasks and converge in one session, the pull request stays a draft
- 2026-12-30 — scope compared before implementation: the issue, the restored contract, the approved design and the diff match; no new impact
- 2026-12-30 — scope compared before T001: the issue, the approved design and the diff agree; only the reproducing test changes
- 2026-12-30 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027","test":"code/backend/tests/contract/test_voice_endpoint.py::test_a_progress_report_never_reaches_the_voice_model","revision":"snapshot:e4630a9e40c0c58605b3ce9f993cb15f33ae3d10b1cb8f8df2173521de96993c","expected":"In a voice call the caller hears no internal steps, no team names and no question twice. Before a quick answer there is at most one short acknowledgement, and in a longer wait short, varied remarks follow, the first ones soon and later ones at growing distances. Text conversations and the console keep showing progress.","actual":"The voice model gets the words of the progress report of the agent to say.","result":"fail"}
- 2026-12-30 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027","test":"code/backend/tests/contract/test_voice_endpoint.py::test_a_progress_report_never_reaches_the_voice_model","revision":"snapshot:97d6d4f4cb3efa51cc2e8c5500d27ae104400f5eab85546fd7c53af8a851701a","expected":"In a voice call the caller hears no internal steps, no team names and no question twice. Before a quick answer there is at most one short acknowledgement, and in a longer wait short, varied remarks follow, the first ones soon and later ones at growing distances. Text conversations and the console keep showing progress.","actual":"the voice model gets none of the words of the report in any of the five cases","result":"pass"}
- 2026-12-30 — scope comparison before T002: the issue, the approved spec, plan and tasks and the diff match, nothing was added to the scope
- 2026-12-30 — T002 implemented: the T001 test, 176 management tests and the quick check pass; the backend suites ran in part, and T002 stays open until the rest has passed
- 2026-12-30 — the 115 tests of the six changed integration files pass on the pushed T002 commit
- 2026-12-30 — scope comparison before T003: the issue, the approved spec, plan and tasks and the diff match, nothing was added to the scope
- 2026-12-30 — T003 implemented: 43 timetable tests, 44 changed integration and load tests and 17 probe tests pass, the new time-dependent test 10 of 10 times; the unchanged suites and the quick check are still open
- 2026-12-30 — scope comparison before T004: the issue, the approved spec, plan and tasks and the diff match, nothing was added to the scope
- 2026-12-30 — T004 implemented: 155 conversation unit tests and 10 selected voice contract tests pass; a longer run of three voice and handover files hit its time limit after 113 passes without a failure, so the rest of those files, the unchanged suites and the quick check are still open for T003 and T004
- 2026-12-30 — paused after the T004 code: session time budget; next are the results of CI for the pushed head, the ticks of T002 to T004 and converge
- 2026-12-30 — the test file of the reproduction changed with T004, because its event reader must accept progress messages; the T001 test ran again with the new file, it fails in all five cases on the unfixed T001 source and passes on the current code
- 2026-12-30 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027","test":"code/backend/tests/contract/test_voice_endpoint.py::test_a_progress_report_never_reaches_the_voice_model","revision":"commit:6b2653a3fa7ac63eb99a4210cfe344f4aa210905","expected":"In a voice call the caller hears no internal steps, no team names and no question twice. Before a quick answer there is at most one short acknowledgement, and in a longer wait short, varied remarks follow, the first ones soon and later ones at growing distances. Text conversations and the console keep showing progress.","actual":"The voice model gets the words of the progress report of the agent to say.","result":"fail"}
- 2026-12-30 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027","test":"code/backend/tests/contract/test_voice_endpoint.py::test_a_progress_report_never_reaches_the_voice_model","revision":"snapshot:9a281e39d51275d69a3435ae98e3b136c0f2ee432792c6e55d47096397142057","expected":"In a voice call the caller hears no internal steps, no team names and no question twice. Before a quick answer there is at most one short acknowledgement, and in a longer wait short, varied remarks follow, the first ones soon and later ones at growing distances. Text conversations and the console keep showing progress.","actual":"the voice model gets none of the words of the report in any of the five cases","result":"pass"}
- 2026-12-30 — paused after the T004 code: session time budget; next are the results of CI for the pushed head, the ticks of T002 to T004 and converge
- 2026-12-30 — resumed: T002, with the open test runs of T002 to T004
- 2026-12-30 — scope comparison on resume: the issue is unchanged, the approved spec, plan and tasks have only the tick of T001 as a difference, and the full diff stays within them
- 2026-12-30 — T002 complete on the code of the last pushed commit: all 2555 unit, contract and integration tests of the backend, 176 management tests and the quick check with 1701 passed and 12 skipped tests
- 2026-12-30 — T003 complete on the same code: the same backend run and quick check, all 30 load tests including the slot release test, and 17 probe tests
- 2026-12-30 — T004 complete on the same code: the same backend run and quick check; the status lines go only to the relay of the console, and the client of simulated calls ignores them
- 2026-12-30 — scope comparison after T004: the issue, the approved spec, plan and tasks and the full diff match; tasks.md differs from the approved one only by its ticks
- 2026-12-30 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027","test":"code/backend/tests/contract/test_voice_endpoint.py::test_a_progress_report_never_reaches_the_voice_model","revision":"snapshot:9a281e39d51275d69a3435ae98e3b136c0f2ee432792c6e55d47096397142057","expected":"In a voice call the caller hears no internal steps, no team names and no question twice. Before a quick answer there is at most one short acknowledgement, and in a longer wait short, varied remarks follow, the first ones soon and later ones at growing distances. Text conversations and the console keep showing progress.","actual":"In a voice call the caller hears no internal steps, no team names and no question twice. Before a quick answer there is at most one short acknowledgement, and in a longer wait short, varied remarks follow, the first ones soon and later ones at growing distances. Text conversations and the console keep showing progress.","result":"pass"}
- 2026-12-30 — the reproduction ran again on the unfixed sources with all five cases failing for the same reason, and all five pass on the current code; the earlier entry of the passing run used other words than the gate accepts
- 2026-12-30 — implementation complete
- 2026-12-30 — converge pass 1 compared every requirement, scenario, plan step and task with the code and found no gap; the pass is not finished, because the summary job Project checks was still queued when the session time ended. All other jobs of the CI run for 95e125a0 had passed or were skipped: https://github.com/PerfectThymeTech/allegro/actions/runs/52669358560
- 2026-12-30 — paused in converge after pass 0: session time budget
- 2026-12-30 — resumed: record the passing regression on the merged code and finish converge pass 1; scope unchanged, the merge of main changed only the endpoint of the simulated caller, its tests and one paragraph of the docs
- 2026-12-30 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027","test":"code/backend/tests/contract/test_voice_endpoint.py::test_a_progress_report_never_reaches_the_voice_model","revision":"snapshot:de8e8d55b455b7099529f8e525fd8bf254155eaacbe71084fe3b9a1be7f0e4f6","expected":"In a voice call the caller hears no internal steps, no team names and no question twice. Before a quick answer there is at most one short acknowledgement, and in a longer wait short, varied remarks follow, the first ones soon and later ones at growing distances. Text conversations and the console keep showing progress.","actual":"In a voice call the caller hears no internal steps, no team names and no question twice. Before a quick answer there is at most one short acknowledgement, and in a longer wait short, varied remarks follow, the first ones soon and later ones at growing distances. Text conversations and the console keep showing progress.","result":"pass"}
- 2026-12-30 — the whole test file of the reproducer ran on the merged code: 342 passed in 7 min 38 s
- 2026-12-30 — paused in converge after pass 0: session time budget; Project checks of f5d12294 was still running, main not merged as the maintainer asked
