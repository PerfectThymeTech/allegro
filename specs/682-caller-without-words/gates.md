---
feature: 682-caller-without-words
issue: 682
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

# Gate ledger: 682-caller-without-words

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

- 2026-12-31 — agent decision (visual): no new visual and no diagram; the pages stay as they are
- 2026-12-31 — clarify round 1: 3 question(s) posted
- 2026-12-31 — resumed: the issue, the linked specs, the design and the full diff were compared; the scope and the evidence track are unchanged
- 2026-12-31 — clarify round 1: 3 answered, 0 deferred, by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/685#issuecomment-8256340504
- 2026-12-31 — clarify passed after 1 round: a fresh scan found nothing left to ask
- 2026-12-31 — plan done: one changed check, one shared function and one log field; the regression and the design were tried on a copy outside the repository, and no product code changed
- 2026-12-31 — tasks done: 4 tasks in 3 stories, the first one is the failing test
- 2026-12-31 — analyze pass 1: 2 findings, 1 MEDIUM and 1 LOW, both settled as agent decisions; the size is within the limits
- 2026-12-31 — agent decision Q4 (F1, MEDIUM): each text request first checks that a conversation slot is free — the documentation promises that people come first
- 2026-12-31 — agent decision Q5 (F2, LOW): T003 also runs the tests of the judges — it changes their service
- 2026-12-31 — plan changed for Q4: the tasks were checked again and T003 was completed
- 2026-12-31 — analyze pass 2: no findings; the two new cases for the free slot and for a stop during the pause also passed in the trial
- 2026-12-31 — analyze passed after 2 passes; waiting for approval
- 2026-12-31 — approved for implementation by marvinbuss
- 2026-12-31 — approval source: https://github.com/PerfectThymeTech/allegro/pull/685#issuecomment-8256756366 for the design at 0bab7d84, with the agent decisions Q4 and Q5; a cancelled Foundation CI of the draft before T004 means nothing
- 2026-12-31 — resumed: the issue, the linked specs, the approved design and the full diff were compared; the scope and the evidence track are unchanged, next is T001
- 2026-12-31 — reproduction {"requirement":"specs/363-voice-callers/spec.md#FR-007","test":"code/backend/tests/contract/test_caller_voice_words.py::test_a_caller_that_goes_on_without_words_waits","revision":"snapshot:0e38ad79fbbc6f60f5daf4fa34f1dee8031b5bc504d4eef01878fd7fd47ebc90","expected":"A simulated caller that goes on without words waits and its call goes on, an answer that can't be used is asked for once more, and a call that its model ended has the fixed reason code in the log.","actual":"The call ends with caller_failed after the first turn, because an answer that goes on with an empty message is refused as unusable.","result":"fail"}
- 2026-12-31 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-007","test":"code/backend/tests/contract/test_caller_voice_words.py::test_a_caller_that_goes_on_without_words_waits","revision":"snapshot:1caee086217b4c857efe08565e51a6b7cf52872a52bf2bfe9c845843f372f41d","expected":"A simulated caller that goes on without words waits and its call goes on, an answer that can't be used is asked for once more, and a call that its model ended has the fixed reason code in the log.","actual":"A simulated caller that goes on without words waits and its call goes on, an answer that can't be used is asked for once more, and a call that its model ended has the fixed reason code in the log.","result":"pass"}
- 2026-12-31 — T003: compared the issue, the approved design and the diff including uncommitted changes. Scope is unchanged. The new cases failed before the code and pass now, 71 tests in five files. The 12 cases that depend on time passed 10 of 10 runs while other tests ran. The quick check passed with 1712 tests.
- 2026-12-31 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-007","test":"code/backend/tests/contract/test_caller_voice_words.py::test_a_caller_that_goes_on_without_words_waits","revision":"snapshot:4dbd3d15ce61ecd5289692706f8945193dc94e49a3360a913f88298a8abebab4","expected":"A simulated caller that goes on without words waits and its call goes on, an answer that can't be used is asked for once more, and a call that its model ended has the fixed reason code in the log.","actual":"A simulated caller that goes on without words waits and its call goes on, an answer that can't be used is asked for once more, and a call that its model ended has the fixed reason code in the log.","result":"pass"}
- 2026-12-31 — T004: compared the issue, the approved design and the diff including uncommitted changes. Scope is unchanged. Two of the three new cases failed before the code because the event had no reason, and all pass now, 78 tests in two files. The new cases passed 10 of 10 runs while other tests ran. The quick check passed with 1712 tests.
