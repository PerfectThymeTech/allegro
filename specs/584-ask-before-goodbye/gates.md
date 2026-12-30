---
feature: 584-ask-before-goodbye
issue: 584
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

# Gate ledger: 584-ask-before-goodbye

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

- 2026-12-30 — clarify round 1: 1 question(s) posted
- 2026-12-30 — clarify round 1: 1 answered, 0 deferred
- 2026-12-30 — resumed: issue, open pull request 589 and the branch compared with the spec; scope and impacts unchanged, no approval exists yet
- 2026-12-30 — agent decision Q2 (help text): the help text of the idle timeout is corrected on Channels and Settings — it would be wrong for voice calls after this change
- 2026-12-30 — agent decision (visual): the same help text in the same place, with one more sentence, and no diagram in the spec — only wording changes
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze started
- 2026-12-30 — agent decision Q3 (A1 and A2, LOW): the plan says that times are compared only within one connection of the voice model, with a test, and T004 names all documents about idle time — both close gaps and change no behavior of the spec
- 2026-12-30 — plan and tasks updated after analyze pass 1
- 2026-12-30 — analyze passed after 2 passes; waiting for approval
- 2026-12-30 — approval question Q4 posted for the design at 644beae7
- 2026-12-30 — Q4 answered A in pull request comment 8207318653: spec, plan and tasks at 47747832 approved for implementation by marvinbuss with the agent decisions Q2, Q3 and visual
- 2026-12-30 — resumed: issue, the open pull request 589 and the full diff compared with the approved design; scope and impacts unchanged; an answer without a listed phrase gets the question at the normal limit, as FR-005 says
- 2026-12-30 — scope compared before T001: issue, approved design at 47747832 and diff agree, no new impact
- 2026-12-30 — reproduction {"requirement":"specs/584-ask-before-goodbye/spec.md#requirements","test":"code/backend/tests/integration/test_idle_question.py::test_a_silent_caller_is_asked_before_the_goodbye","revision":"snapshot:b5e585b0625be5c5856cd18739857599bd9f3dee0b1529976715a80e66b0aa1d","expected":"one question at the first idle limit, the goodbye after another","actual":"the goodbye starts at the first idle limit and no question is sent","result":"fail"}
- 2026-12-30 — scope compared before T002: issue, approved design at 47747832 and diff agree, no new impact
- 2026-12-30 — T002 checked: 2077 backend tests passed, the new tests passed 10 times while other tests ran, the quick check passed
- 2026-12-30 — scope compared before T003: issue, approved design at 47747832 and diff agree, no new impact; the two new tests failed on the old help text and pass with the new one
- 2026-12-30 — regression {"requirement":"specs/584-ask-before-goodbye/spec.md#requirements","test":"code/backend/tests/integration/test_idle_question.py::test_a_silent_caller_is_asked_before_the_goodbye","revision":"commit:4bcec750a89a7601b1b678e816eaef4e6ba7cc55","expected":"one question at the first idle limit, the goodbye after another","actual":"one question at the first idle limit, the goodbye after another","result":"pass"}
- 2026-12-30 — scope compared before T004 and with the full diff: issue, approved design at 47747832 and diff agree, no new impact
- 2026-12-30 — regression {"requirement":"specs/584-ask-before-goodbye/spec.md#requirements","test":"code/backend/tests/integration/test_idle_question.py::test_a_silent_caller_is_asked_before_the_goodbye","revision":"snapshot:6831aac72144adfa80539d67f575253fd6e13466a62e323748035d688bb47175","expected":"one question at the first idle limit, the goodbye after another","actual":"one question at the first idle limit, the goodbye after another","result":"pass"}
- 2026-12-30 — T004 checked: the full test scope of the task had 2115 passed and 1 failed; after a one-line fix the 151 tests of the affected files and the quick check passed; the full scope was not run again and is left to CI; the new call test passed 10 times under load
- 2026-12-30 — paused after T004: session time budget; next are the implementation gate and converge with green Project checks
- 2026-12-30 — resumed: implementation gate and converge pass 1; main merged with pull request 579; issue, approved design at 47747832 and full diff compared, scope and impacts unchanged
- 2026-12-30 — implementation complete
