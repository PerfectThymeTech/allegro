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
implement: done
converge: converged
converge_passes: 1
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
- 2026-12-31 — implementation complete; the docs check passed with all diagrams
- 2026-12-31 — final-reassessment {"type":"full","changes":"Compared the issue, the approved design, the answers Q1 to Q6 and every key with the full diff to main. Scope is unchanged and there is no gap: the wait, the one second request within 30 seconds, the limit of 200 requests, the free slot before each text request, the reason in the log and the documents are as approved, and the console needs no change. Run again in this pass: 126 tests in seven files with the regression, the quick check with 1712 tests, and the documentation check. Project checks is pending for a6391b23 in run 52985243430, and no job had failed: https://github.com/PerfectThymeTech/allegro/actions/runs/52985243430. CodeQL in the session skipped its analysis because of the size, so it proves nothing.","request":{"selection":{"snapshot":{"feature":"682-caller-without-words","approval":"commit:fe8944f1d29ae42e2f70e8164af53de3ed4be8e2","head":"commit:a6391b23520f27a3ec30689dd5c52f3350e0e844","tree":"commit:804ce80f8593cbc1b0d8fb4e72bd2db8b376a3c1","base":"commit:cf43aaf7dc5813b4ed157921cc247d87be52fe64","inputs":{"spec":"sha256:b26129882b6aa7bb407acd7b66c90a2af108e6053b317325877847ef8b4ad75f","plan":"sha256:3ce0a7a84669abd6efda686e10aeedbb59c89a47cc5e0ceec23bde8ebde32d32","tasks":"sha256:5adbe57e0746140b72dc128fe775d55efafdfcf9a38c647aa584346eac158105","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007"],"acceptance":["US1/AC1","US1/AC2","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US3/AC1","US3/AC2"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005"],"plan":["plan:wait","plan:asked-twice","plan:shared-time-limit","plan:request-limit","plan:text-slot","plan:refusal","plan:documents"],"tasks":["T001","T002","T003","T004"],"constitution":["constitution:II","constitution:III","constitution:IV","constitution:VI","constitution:VII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XVI","constitution:XVIII"],"tests":["test:regression","test:second-request-table","test:request-limit","test:text-second-request","test:text-slot","test:refusal","test:words-check"]},"checks":["Project checks","caller regression","second request and reason tests","quick check","documentation check"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"caller regression":{"outcome":"success"},"second request and reason tests":{"outcome":"success"},"quick check":{"outcome":"success"},"documentation check":{"outcome":"success"}}},"approval":"commit:fe8944f1d29ae42e2f70e8164af53de3ed4be8e2","snapshot":"snapshot:4dbd3d15ce61ecd5289692706f8945193dc94e49a3360a913f88298a8abebab4","pass":1}
- 2026-12-31 — converged after 1 pass; Project checks pending for a6391b23 in run 52985243430: https://github.com/PerfectThymeTech/allegro/actions/runs/52985243430
