---
feature: 556-partial-voice-request
issue: 556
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
updated: 2026-12-29
---

# Gate ledger: 556-partial-voice-request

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

- 2026-12-29 — clarify passed after 0 round(s): the full scan found no open choice. Issue 556 decides the behavior, the late words, the test and the place of the fix. Assumptions, to be confirmed with the approval: earlier words that never became a request count to the next request, as the runtime already does it, only the last entry of a request gets the mark, and the mark stays when the missing words arrive later
- 2026-12-29 — plan and tasks written: two tasks. The planned fix was tried in a scratch copy outside the repository. research.md has the results and what the trial did not cover
- 2026-12-29 — analyze passed after 1 pass(es): no finding, 2 tasks, all requirements covered. Waiting for approval
- 2026-12-29 — approved for implementation by @marvinbuss: Q1 A for the design at 1a3dff9, https://github.com/PerfectThymeTech/allegro/pull/558#issuecomment-8190112391
- 2026-12-29 — scope reassessed before T001: main merged with 550. Issue, approved design and names of the changed functions are the same, 546 and 552 were already in the base of the design. Scope unchanged
- 2026-12-29 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling","test":"code/backend/tests/integration/test_conversation.py::test_a_cut_off_voice_request_is_partial_after_the_voice_model_spoke","revision":"snapshot:e93463f8f6c0b48d4b58a02f517ccd6749d9a5d685b867befce43384f53b2478","expected":"When the caller's transcript has not caught up at the end of the transcription wait, the caller's last recorded words of that request are marked as partial, also if they were recorded before because the voice model spoke.","actual":"In both cases the words of the caller reach Routing without the mark that the rest is not transcribed, because the speaker change recorded them as complete.","result":"fail"}
- 2026-12-29 — regression {"requirement":"specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling","test":"code/backend/tests/integration/test_conversation.py::test_a_cut_off_voice_request_is_partial_after_the_voice_model_spoke","revision":"snapshot:73f841250aabe33d18da8d936d92e9d1a3db6e30023918f5218e71a85f4a1170","expected":"When the caller's transcript has not caught up at the end of the transcription wait, the caller's last recorded words of that request are marked as partial, also if they were recorded before because the voice model spoke.","actual":"When the caller's transcript has not caught up at the end of the transcription wait, the caller's last recorded words of that request are marked as partial, also if they were recorded before because the voice model spoke.","result":"pass"}
- 2026-12-29 — T002 checks on the final code: both regression cases and all edge cases pass, also in 12 parallel repeats. The named run has 984 passes, the quick check is green. Breaking the fix in three ways makes the edge cases fail
- 2026-12-29 — scope reassessed after T002: the diff changes the two planned source files and the two planned test files, as the approved design describes. Scope unchanged
- 2026-12-29 — implementation complete
