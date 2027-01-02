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
implement: done
converge: converged
converge_passes: 1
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
- 2027-01-02 — implementation complete
- 2027-01-02 — scope comparison for the final diff: the issue, the answers of the maintainer, the approved design and the whole diff cover the same parts; the evidence and the track stay the same
- 2027-01-02 — final-reassessment {"type":"full","changes":"Pass 1 compared the whole diff to the base with every requirement, scenario, success criterion, plan statement, task, principle and test, and found no gap. Spec and plan are unchanged since the approval, and tasks only got ticks. Production code has 80 added and 34 removed lines in 11 files, as in the approved trial. Run on this code: 360 console tests of the calls, the runs and both pages with the reproducer, 245 runtime tests of the caller side, the log and the admission, and the quick check with 1712 tests, all passed. The joint journey runs both real apps: its four calls passed, and a temporary observation outside the repository showed that the runtime confirmed the stop of the side of Allegro in each of them, which the second start needs. Project checks is pending: the run of this head is still going, and none of its jobs has failed. The documentation check runs there. The voice service itself was a stand-in everywhere, and nothing was tried in int","request":{"selection":{"snapshot":{"feature":"717-caller-start-again","approval":"commit:b888e7c36c45daeac12455e718076b117825f990","head":"commit:3aaf4f905084ea691f59516c6192f4533086f5d5","tree":"commit:0d3823e1a28bc0b0fd55ec78c466686510367d0e","base":"commit:fe2617687ca4db97fcd8cde7945c6fc96a6ae52f","inputs":{"spec":"sha256:1df37448caa201a1b0769463eb522e5823426fedfc9f28482439c56e616e0521","plan":"sha256:3408dae9ce93681e51ebb0bd0d579d3a43ef4dba1212a405e6f065bcdb583f6b","tasks":"sha256:55fe5aecac058bf488b38e0d573cec8506b05d999852ebd0e8d6c5f41637f16e","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US2/AC5","US3/AC1","US3/AC2","US3/AC3","US4/AC1","US4/AC2"],"success":["SC-001","SC-002","SC-003","SC-004"],"plan":["plan:first-word","plan:caller-side-only","plan:second-start","plan:opening","plan:result-line","plan:log-cause","plan:tests","plan:documents","plan:size","plan:rollback"],"tasks":["T001","T002","T003","T004"],"constitution":["constitution:II","constitution:III","constitution:VI","constitution:VII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XVI","constitution:XVII","constitution:XVIII"],"tests":["test:reproducer","test:second-start","test:restart","test:greeting-and-recording","test:result-line","test:single-try","test:log-cause","test:failed-send","test:confirmed-stop"]},"checks":["Project checks","reproducer and feature tests","runtime tests of the change","joint caller journey","quick check"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"reproducer and feature tests":{"outcome":"success"},"runtime tests of the change":{"outcome":"success"},"joint caller journey":{"outcome":"success"},"quick check":{"outcome":"success"}}},"approval":"commit:b888e7c36c45daeac12455e718076b117825f990","snapshot":"snapshot:fc2dd6dca1f78eff5f7620486cedb50fac32d977d2d17fde15ad599e5d65e22f","pass":1}
- 2027-01-02 — converged after 1 pass(es); Project checks is pending, all other checks passed
