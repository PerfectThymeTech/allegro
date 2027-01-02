---
feature: 715-short-silence-no-gap
issue: 715
awaiting: agent
clarify: passed
clarify_rounds: 0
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
updated: 2027-01-02
---

# Gate ledger: 715-short-silence-no-gap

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

- 2027-01-02 — specified from issue 715 as a repair of FR-024 of feature 007. A search of the shared history, the log fields and the documents found the places that the rule touches
- 2027-01-02 — clarify passed after 0 round(s): the full scan found no open choice. Issue 715 decides the limit, the wait, the mark, the log and the documents. Assumptions, to be confirmed with the approval: a request without any transcribed word is waited for and counted as today, exactly 1.5 seconds is not marked, and the limit is fixed in the code
- 2027-01-02 — agent decision: no diagram or mock-up, because no page or flow between services changes
- 2027-01-02 — plan and tasks done: standard track, one rule for the wait, the mark and the log, two tasks; the source of the restored behavior is the implemented contract of feature 007
- 2027-01-02 — analyze pass 1: 1 finding, LOW. F1: T002 and the plan move the times of cut-off requests only, but the existing test of words that arrive during the wait also has a gap below the limit
- 2027-01-02 — agent decision Q1 (F1, LOW): T002 moves the times of every test that expects the mark or a wait — otherwise the test of words that arrive during the wait could no longer show a wait
- 2027-01-02 — tasks checked again after the wording change in the plan: still two tasks with the same scope
- 2027-01-02 — analyze pass 2: 1 finding, LOW. F2: the docs check that T002 names stops in a new environment, because no step prepares its browser. F1 is resolved
- 2027-01-02 — agent decision Q2 (F2, LOW): T002 and the quickstart name the step that prepares the browser — with it, the docs check passed on this branch
- 2027-01-02 — analyze passed after 3 pass(es): no open finding, 2 tasks, all requirements covered; waiting for approval
- 2027-01-02 — approval requested in Q3 for the design at 5f73d35e
- 2027-01-02 — approved for implementation by marvinbuss (Q3: A, design 5f73d35e, with the four assumptions and the agent decisions Q1 and Q2): https://github.com/PerfectThymeTech/allegro/pull/716#issuecomment-8298000989
- 2027-01-02 — scope compared before T001: issue 715, the contract of feature 007, the approval comment, the design approved at 5f73d35e and the diff, which holds only the feature artifacts; unchanged. The comment adds one working direction: a red or cancelled Project checks of the draft means nothing before all tasks are ticked
- 2027-01-02 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling","test":"code/backend/tests/integration/test_voice_transcript_gap.py::test_a_short_silence_before_the_handover_is_no_gap","revision":"snapshot:ddb496ca283f679c90ec0a0ab2501d1360f6b4c32d4349186dac3ed446089980","expected":"The caller's words count as cut off only if the last transcribed word ends more than 1.5 seconds before the handover. A complete request reaches the agent without the mark and without waiting.","actual":"With a last word 0.7 seconds before the handover, the agent got the words with the mark for a missing rest, with no configured wait and with a wait of 2 seconds","result":"fail"}
- 2027-01-02 — scope compared before T002: issue, linked contract, approval comment, design approved at 5f73d35e and the diff, now with the new test file; unchanged
- 2027-01-02 — regression {"requirement":"specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling","test":"code/backend/tests/integration/test_voice_transcript_gap.py::test_a_short_silence_before_the_handover_is_no_gap","revision":"snapshot:f88fb1921f42d50b8ad2c2197af22faf7cb3646a72ac5a09b6122244124fd3a6","expected":"The caller's words count as cut off only if the last transcribed word ends more than 1.5 seconds before the handover. A complete request reaches the agent without the mark and without waiting.","actual":"The caller's words count as cut off only if the last transcribed word ends more than 1.5 seconds before the handover. A complete request reaches the agent without the mark and without waiting.","result":"pass"}
- 2027-01-02 — T002 also moved two times in the load test for the handover capacity: its slow transcript had a gap of 50 ms and would no longer have waited. In scope of the re-timed tests, no design change
- 2027-01-02 — scope compared after the last task and before converge pass 1: issue 715, the linked contract, the approval comment, the design approved at 5f73d35e and the full diff agree; only the three named source files, the named tests, the load test, four documents and this directory changed. No new impact, no gate reopens
- 2027-01-02 — implementation complete: 2 of 2 tasks
