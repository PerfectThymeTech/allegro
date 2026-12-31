---
feature: 654-silent-voice-callers
issue: 654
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
updated: 2026-12-31
---

# Gate ledger: 654-silent-voice-callers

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

- 2026-12-30 — agent decision (visual): no new visual and no diagram; the pages keep their structure
- 2026-12-30 — clarify round 1: 4 question(s) posted
- 2026-12-30 — clarify round 1: 4 answered, 0 deferred
- 2026-12-30 — resumed: scope compared with the issue and the reply of marvinbuss; the reply adds one number to the log entry, and the page gets one sentence, so interaction becomes yes; the track stays high-risk
- 2026-12-30 — agent decision Q5: the longest time runs from the first attempt, also when the second one is heard, and is left out without any sound — only so it shows voices that start later than 4 seconds
- 2026-12-30 — agent decision Q6: a turn that is dropped only after both attempts had no sound stays silent in the count, and so does one whose voice starts still later — both attempts failed as Q2 describes
- 2026-12-30 — clarify passed after 1 round; fresh scan found no remaining questions
- 2026-12-30 — clarify reopened for one edge case: late words count as said only until the caller is asked again, part of agent decision Q6; fresh scan found nothing else
- 2026-12-30 — plan created or updated: the event of the first attempt comes first and stands alone, as the maintainer asked
- 2026-12-30 — tasks created or updated
- 2026-12-30 — plan and tasks corrected before analysis: the time of the failure with a slow text model, the exact fields of the error, and the field names in the tasks
- 2026-12-30 — analyze pass 1: 1 finding (A1, LOW): the check of T003 leaves out the unit tests of the public reasons and the log fields, which it changes
- 2026-12-30 — agent decision Q7 (A1, LOW): T003 also runs the unit tests of the public reasons and the log fields — both lists change there, and a mistake then shows before the push
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approval requested; the answers Q1 to Q4 are in https://github.com/PerfectThymeTech/allegro/pull/656#issuecomment-8238414108
- 2026-12-31 — approved for implementation by marvinbuss, with the agent decisions Q5 to Q7, for the design at afdead6f: https://github.com/PerfectThymeTech/allegro/pull/656#issuecomment-8238705626
- 2026-12-31 — the approver asks to record Project checks as pending with the number of its run and not to wait for it, and to keep the pull request a draft until converge is done
- 2026-12-31 — scope compared before T001: the issue, its comments and the approved design are unchanged, and main has nothing new for this feature
- 2026-12-31 — reproduction {"requirement":"specs/363-voice-callers/spec.md#FR-003","test":"code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_voice_that_only_speaks_when_asked_says_every_turn","revision":"snapshot:dc19d900adfae5219738c06f571320a59d23b1780cfbc40441149f6e05e588ac","expected":"A simulated caller says the words of every turn, words without sound are given to its voice once more, and a caller that stays silent ends the call as failed on its own side.","actual":"No sound of the caller arrives in its first turn: the voice confirmed the words, but it was never asked to say them.","result":"fail"}
- 2026-12-31 — reproduction {"requirement":"specs/363-voice-callers/spec.md#FR-003","test":"code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_voice_that_only_speaks_when_asked_says_every_turn","revision":"snapshot:175887923e76860af495b915fbe145aad4952a9123c83b212f944000ef1d2a2e","expected":"A simulated caller says the words of every turn, words without sound are given to its voice once more, and a caller that stays silent ends the call as failed on its own side.","actual":"No sound of the caller arrives in its first turn on the unrepaired code, also with the updated tests of the same file: the voice was never asked to say the words.","result":"fail"}
- 2026-12-31 — T002 has two commits: its test changes are committed first and seen to fail, because the gate compares the whole test file of the reproduction with the current one
- 2026-12-31 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-003","test":"code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_voice_that_only_speaks_when_asked_says_every_turn","revision":"snapshot:0c5ad38b391dedb7449759ab84514ec4ddc2108d66cfe9b709c50b7e6472ae13","expected":"A simulated caller says the words of every turn, words without sound are given to its voice once more, and a caller that stays silent ends the call as failed on its own side.","actual":"A simulated caller says the words of every turn, words without sound are given to its voice once more, and a caller that stays silent ends the call as failed on its own side.","result":"pass"}
- 2026-12-31 — reproduction {"requirement":"specs/363-voice-callers/spec.md#FR-003","test":"code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_voice_that_only_speaks_when_asked_says_every_turn","revision":"snapshot:632f8fb24d1373f8429da0de2fb90bf0b8bfef84709a6ba39a11fb98544bf150","expected":"A simulated caller says the words of every turn, words without sound are given to its voice once more, and a caller that stays silent ends the call as failed on its own side.","actual":"No sound of the caller arrives in its first turn on the unrepaired runtime, repeated with the corrected test file: the voice was never asked to say the words.","result":"fail"}
- 2026-12-31 — the event of the first attempt was put back for one commit only to repeat the reproduction: the test for a drop without words needed a voice with sound, because words without sound no longer count as said, and the gate compares the whole test file
- 2026-12-31 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-003","test":"code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_voice_that_only_speaks_when_asked_says_every_turn","revision":"snapshot:def1def9dfa60d0824ffa8c76b825041bf00006347d8afaae2f2aced5f5f7279","expected":"A simulated caller says the words of every turn, words without sound are given to its voice once more, and a caller that stays silent ends the call as failed on its own side.","actual":"A simulated caller says the words of every turn, words without sound are given to its voice once more, and a caller that stays silent ends the call as failed on its own side.","result":"pass"}
- 2026-12-31 — T003 done: the tests for the second attempt are in a new file, test_caller_voice_silence.py, so that later changes to them do not touch the file of the repair proof. The 9 new cases failed before the change and passed 10 times in a row beside the quick check and the other tests. All 138 tests that the task names pass
- 2026-12-31 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-003","test":"code/backend/tests/contract/test_caller_voice_endpoint.py::test_a_voice_that_only_speaks_when_asked_says_every_turn","revision":"snapshot:7e0c1dc0bef9b58f4342b622a56112fdf144836d1cb11f3eeb7c9e1160869ca6","expected":"A simulated caller says the words of every turn, words without sound are given to its voice once more, and a caller that stays silent ends the call as failed on its own side.","actual":"A simulated caller says the words of every turn, words without sound are given to its voice once more, and a caller that stays silent ends the call as failed on its own side.","result":"pass"}
- 2026-12-31 — T004: the four new cases failed before the change for the expected reasons. After it, all 152 tests of the two named files pass, and the quick check passes.
