---
feature: 717-caller-start-again
issue: 717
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
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2027-01-02
---

# Gate ledger: 717-caller-start-again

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

- 2027-01-02 — scope comparison: the spec keeps every point of the issue; the source is FR-009 of feature 513; the intent changes because that rule and FR-006 of feature 126 repeat no broken call
- 2027-01-02 — agent decision (visual): plain text in the existing result, no new control, and one more branch in the maintained diagram of a run — the page keeps its reading order and a second start is rare; where the text appears is asked in Q1
- 2027-01-02 — clarify round 1: 2 question(s) posted
- 2027-01-02 — scope comparison: the issue is unchanged; the answers of round 1 narrow the result to one line, leave single tries and the diagram as they are and set a limit of about 80 new lines of production code; no impact is added or dropped
- 2027-01-02 — clarify round 1: 2 answered, 0 deferred
- 2027-01-02 — the person replaced the earlier agent decision (visual): one plain line in the result, no change of the dialog and no new branch in the diagram
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 1: 3 findings, one MEDIUM and two LOW, all settled as agent decisions
- 2027-01-02 — agent decision Q3 (F1, MEDIUM): a session names a failed send once and a failed read as today — one shared limit hid the close code of the later read
- 2027-01-02 — agent decision Q4 (F2, LOW): plan and research say that a failed send of sound already leaves the entry unavailable without a reason — the earlier text said that nothing is logged
- 2027-01-02 — agent decision Q5 (F3, LOW): the plan says that the other side of a single try is ended by the same stop — its result stays an error
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks rechecked against the corrected plan: only the expected log entries of T004 change
- 2027-01-02 — analyze passed after 2 pass(es); waiting for approval
- 2027-01-02 — asked for implementation approval as Q6 for the clean design of pass 2
- 2027-01-02 — Q6 answered with A by marvinbuss for the design revision 970495ad, which also confirms the agent decisions Q3 to Q5: https://github.com/PerfectThymeTech/allegro/pull/718#issuecomment-8302331663
- 2027-01-02 — approved for implementation by @marvinbuss
- 2027-01-02 — scope comparison: issue, answers and the approved design are unchanged; no code has changed yet; the main branch merges without conflict and isn't needed
- 2027-01-02 — reproduction {"requirement":"specs/513-voice-caller-runs/spec.md#FR-009","test":"code/management/tests/integration/test_voice_calls.py::test_a_second_start_saves_a_call_whose_caller_breaks_first","revision":"snapshot:d90cc203deea8ecbc5db0a391829f5757b7097f4387df070dddb829265220517","expected":"A call of a run whose simulated caller's side fails before the first word is started once more and judged normally, the result of the run names it as started twice, and the log names the fixed cause of the failure on the caller's side.","actual":"The call was an error with conversation_broke after one start, and there was no second start.","result":"fail"}
- 2027-01-02 — scope comparison before T001 and T002: the issue and the approved design are unchanged, and the diff has only the failing test
- 2027-01-02 — regression {"requirement":"specs/513-voice-caller-runs/spec.md#FR-009","test":"code/management/tests/integration/test_voice_calls.py::test_a_second_start_saves_a_call_whose_caller_breaks_first","revision":"snapshot:ba69f9b7890907b2ebc050ca9c3352b433e9837c4f6f545d0e436f8f43aa61be","expected":"A call of a run whose simulated caller's side fails before the first word is started once more and judged normally, the result of the run names it as started twice, and the log names the fixed cause of the failure on the caller's side.","actual":"A call of a run whose simulated caller's side fails before the first word is started once more and judged normally, the result of the run names it as started twice, and the log names the fixed cause of the failure on the caller's side.","result":"pass"}
- 2027-01-02 — T002: the four named test files pass with 225 tests and the quick check passes; the new tests passed 11 times in a row, also while other tests were running; six deliberate faults in the new rules were each found by a test
- 2027-01-02 — T002 corrected before its push: its new tests had changed the file of the reproducer, and SDD gates ties the reproduction to an unchanged test file. They are now in the new test_second_start.py beside it, and test_voice_calls.py is as in T001 again. The new tests passed 10 more times in a row. The tests of T003 go to the new file too
- 2027-01-02 — regression {"requirement":"specs/513-voice-caller-runs/spec.md#FR-009","test":"code/management/tests/integration/test_voice_calls.py::test_a_second_start_saves_a_call_whose_caller_breaks_first","revision":"snapshot:63f62fc1fb20701cc48b0a84deaaa7b3abfd6b1ded8b9ff4218948ec4b1a56f2","expected":"A call of a run whose simulated caller's side fails before the first word is started once more and judged normally, the result of the run names it as started twice, and the log names the fixed cause of the failure on the caller's side.","actual":"A call of a run whose simulated caller's side fails before the first word is started once more and judged normally, the result of the run names it as started twice, and the log names the fixed cause of the failure on the caller's side.","result":"pass"}
- 2027-01-02 — scope comparison before T003: the issue, the answers and the approved design are unchanged; the diff has the second start, its tests and its docs only
- 2027-01-02 — T003: its test failed first in the three cases with a second start, because the line was missing, and passed 10 times in a row with it. The tests of both pages and the quick check pass. Two stand-ins for a run in test_callers_state.py had no items and no callers, so they got empty ones
- 2027-01-02 — scope comparison for T004 and the final diff: the issue, the approved design and the whole diff cover the same parts, the evidence and the track stay the same
- 2027-01-02 — T004 done: the new tests first failed only because the cause and the entry of a failed send were missing. Now 307 tests of the changed and related backend files pass, the new cases of the endpoint passed ten times in a row, and the quick check passes with 1712 tests. Production code has 80 added and 34 removed lines in 11 files, as in the approved trial
- 2027-01-02 — regression {"requirement":"specs/513-voice-caller-runs/spec.md#FR-009","test":"code/management/tests/integration/test_voice_calls.py::test_a_second_start_saves_a_call_whose_caller_breaks_first","revision":"snapshot:fc2dd6dca1f78eff5f7620486cedb50fac32d977d2d17fde15ad599e5d65e22f","expected":"A call of a run whose simulated caller's side fails before the first word is started once more and judged normally, the result of the run names it as started twice, and the log names the fixed cause of the failure on the caller's side.","actual":"A call of a run whose simulated caller's side fails before the first word is started once more and judged normally, the result of the run names it as started twice, and the log names the fixed cause of the failure on the caller's side.","result":"pass"}
