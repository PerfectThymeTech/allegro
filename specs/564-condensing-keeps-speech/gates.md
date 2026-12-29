---
feature: 564-condensing-keeps-speech
issue: 564
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-29
---

# Gate ledger: 564-condensing-keeps-speech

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

- 2026-12-29 — clarify passed after 0 round(s): the full scan found no open choice. Issue 564 decides the order, the limits, the mark for missing words, the case with nothing recorded and the sequence after pull request 558
- 2026-12-29 — clarify rescan after a correction of the entry limit edge case: condensing always frees at least one entry, so it cannot exceed that limit. No open choice, no other change
- 2026-12-29 — plan created or updated
- 2026-12-29 — tasks created: 2 tasks
- 2026-12-29 — analyze pass 1: one low finding, the plan did not say that the mark for missing words and the condensing cannot overlap. Checked in the code and added to the plan by the agent, no change of scope or tasks
- 2026-12-29 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-29 — implementation approval posted as question 1. The first task also waits until pull request 558 is in main
- 2026-12-29 — resumed: approval answered, next task T001. Pull request 558 is in main and main is merged into the branch
- 2026-12-29 — scope compared on resume: issue, approved design at 5f90fe4 and full diff match, no new impact. The final condense of pull request 558 keeps the words of an open request that are in the new history, so the plan fits without a change
- 2026-12-29 — approved for implementation by @marvinbuss: design at 5f90fe4, https://github.com/PerfectThymeTech/allegro/pull/565#issuecomment-8194401116
- 2026-12-29 — scope reassessed before T001: issue, approved design and diff are unchanged, only the merge of main and the approval were added
- 2026-12-29 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/shared-history.md#recording","test":"code/backend/tests/integration/test_voice_delegation_context.py::test_words_spoken_while_the_history_is_condensed_reach_the_agent","revision":"snapshot:4c5758f5ea8d6671d8040c1371cf7c0bf3627ea00381bcd2fb67130ec56d917f","expected":"Words of the caller or the voice assistant that are recorded while the history of a voice call is being condensed are in the history afterwards, in the order of the call.","actual":"The input of the agent ends with the words from before the condensing call. All words of the caller and the voice assistant that were recorded during the call are missing.","result":"fail"}
- 2026-12-29 — T001 corrected before its push: the first version also expected words that are still being spoken, which the spec leaves out. The corrected test fails without the fix because the three recorded entries are missing
- 2026-12-29 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/shared-history.md#recording","test":"code/backend/tests/integration/test_voice_delegation_context.py::test_words_spoken_while_the_history_is_condensed_reach_the_agent","revision":"snapshot:dc6e53f59504b32e93bfe078589b1202a1137ab9e8990e4117fc729e4c098116","expected":"Words of the caller or the voice assistant that are recorded while the history of a voice call is being condensed are in the history afterwards, in the order of the call.","actual":"The input of the agent has only the words of the voice assistant from before the condensing call. The words of the caller, of the voice assistant and of the caller again that were recorded during the call are missing.","result":"fail"}
- 2026-12-29 — Deviation from the split of the tasks: the test for the mark (FR-003) is committed with T001 instead of T002. The gate accepts a reproduction only if its test file stays the same afterwards, and both tests are in one file. Neither commit was pushed. Main is merged again, and both tests were seen failing on the unfixed code, for the missing words
- 2026-12-29 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/shared-history.md#recording","test":"code/backend/tests/integration/test_voice_delegation_context.py::test_words_spoken_while_the_history_is_condensed_reach_the_agent","revision":"snapshot:42cd5b7fa5319400eab3ff4cfedc6ce95d9bd47e264b15c711a2fa0f17fb7c4c","expected":"Words of the caller or the voice assistant that are recorded while the history of a voice call is being condensed are in the history afterwards, in the order of the call.","actual":"The input of the agent has only the words of the voice assistant from before the condensing call. The words of the caller, of the voice assistant and of the caller again that were recorded during the call are missing.","result":"fail"}
- 2026-12-29 — regression {"requirement":"specs/007-shared-conversation-history/contracts/shared-history.md#recording","test":"code/backend/tests/integration/test_voice_delegation_context.py::test_words_spoken_while_the_history_is_condensed_reach_the_agent","revision":"snapshot:36fb0b79b9986e84e18a63c768087ba32458ea3a93c06343eacbd642013aac63","expected":"Words of the caller or the voice assistant that are recorded while the history of a voice call is being condensed are in the history afterwards, in the order of the call.","actual":"Words of the caller or the voice assistant that are recorded while the history of a voice call is being condensed are in the history afterwards, in the order of the call.","result":"pass"}
- 2026-12-29 — T002 checks: the regression and all edge cases pass, the two endpoint tests also in 12 parallel repeats. The named run has 1004 passes and the quick check is green. Both ran before the last merge of main, which changed only harness workflows and documents. With the old loop 6 of the 7 new cases fail, the seventh is the case with nothing recorded. Comparing by content instead of identity makes the case with repeated words fail
- 2026-12-29 — scope reassessed after T002: the diff changes the one planned source file, the two planned test files and the documentation sentence. conversation.py is unchanged. Scope unchanged
- 2026-12-29 — implementation complete
