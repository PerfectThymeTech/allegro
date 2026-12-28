---
feature: 385-unsaved-change-question
issue: 385
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 385-unsaved-change-question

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

- 2026-12-28 — agent decision (visual): no visible change, existing questions reused — the issue notes ask for no new question, text or look
- 2026-12-28 — clarify round 1: 3 question(s) posted
- 2026-12-28 — clarify round 1: 3 answered, 0 deferred. Q1 A (all typed fields that count as unsaved today on the four pages, one mark), Q2 A (Agent Studio and today's page ask only on links that load the console anew) and Q3 A (Datasets unchanged), presentation C385-1. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/477#issuecomment-8143265202; not personal decisions of his
- 2026-12-28 — scope compared with issue 385, its notes, the answers and the full diff: unchanged and as recommended, feature artifacts only. A discarded trial showed that all four pages work with the shared mark alone, so no page is left out
- 2026-12-28 — agent decision Q4 (FR-003): a change that the server refused but the field still shows counts as unsaved — leaving would lose it
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created: one mark in the browser, no page left out; the test order was tried with a discarded prototype
- 2026-12-28 — tasks created: T001 failing test, T002 fix, T003 verification
- 2026-12-28 — merged main (#474 changed the shared leave question); trial repeated on the merged code and discarded: 23 browser tests of Judges, callers and the new regression order pass, 144 unit tests pass in their own process; scope compared, unchanged
- 2026-12-28 — analyze passed after 1 pass(es) at 6031ffe9: no findings, FR-001 to FR-005, SC-001 and SC-002 each have a task; waiting for approval (Q5)
- 2026-12-28 — approved for implementation at 6031ffe9 (Q5 A): spec, plan and T001 to T003, with the agent decisions on the visual result and Q4. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/477#issuecomment-8144976166; not a personal decision of his. No merge
- 2026-12-28 — merged main at cb6e92b (#475, the Quality page; no file of this design). Scope compared with issue 385, the approved design and the full diff: unchanged, no gate reopens
- 2026-12-28 — reproduction {"requirement":"specs/131-judges-library-editor/spec.md#FR-011","test":"code/management/tests/browser/test_judges.py::test_a_change_without_an_answer_is_not_lost_without_a_question","revision":"snapshot:452b449b448d4e7d7ee11a7b9160552b1b0ab09017eae4c5904bfed88085b8cd","expected":"An editor page that asks before discarding unsaved changes also asks when the server has not yet answered the latest change.","actual":"Both rows, today's configuration page and Judges, fail at the first reload: the page never asks while the answer is held back, and the wait for the question runs out.","result":"fail"}
- 2026-12-28 — T001 checks: the regression test fails in both rows for the stated reason, not in setup; ci.py check passes (1959 passed, 9 skipped)
- 2026-12-28 — regression {"requirement":"specs/131-judges-library-editor/spec.md#FR-011","test":"code/management/tests/browser/test_judges.py::test_a_change_without_an_answer_is_not_lost_without_a_question","revision":"snapshot:ac58c26dda44ac1df50f1cb11773dc421c49d2b3bc49c2db1023e241c9d64d4a","expected":"An editor page that asks before discarding unsaved changes also asks when the server has not yet answered the latest change.","actual":"Both rows, today's configuration page and Judges, pass: the page asks while the answer is held back, the text stays, and nobody is asked after saving.","result":"pass"}
- 2026-12-28 — T002 checks: the regression test passes in both rows; ci.py check passes (1959 passed, 9 skipped). Scope compared with issue 385 and the approved design: unchanged, no gate reopens
- 2026-12-28 — T003 checks: 144 unit tests of the draft and the toolbar pass; 96 browser tests of Judges, callers, the session caller, Studio and the configuration editor pass in their own process, with no existing test changed
- 2026-12-28 — T003 manual tries with the server held back, all as the spec says: a trait and a criterion of a caller ask on a link and a reload; Studio asks on a reload and on Test agent and keeps the text; text typed back to the server value does not ask; a refused change and a lost connection keep asking; the name in New judge does not ask. Every other field of the four pages was compared with the code: each one is part of the draft or left out on purpose
- 2026-12-28 — scope compared with issue 385, FR-011 of spec 131, the approved design and the full diff: unchanged, only ticks differ, no gate reopens
- 2026-12-28 — the record below replaces the earlier regression record, which described the result in other words than the expected outcome; the code is the same and both rows passed again in the run of T003
- 2026-12-28 — regression {"requirement":"specs/131-judges-library-editor/spec.md#FR-011","test":"code/management/tests/browser/test_judges.py::test_a_change_without_an_answer_is_not_lost_without_a_question","revision":"snapshot:ac58c26dda44ac1df50f1cb11773dc421c49d2b3bc49c2db1023e241c9d64d4a","expected":"An editor page that asks before discarding unsaved changes also asks when the server has not yet answered the latest change.","actual":"An editor page that asks before discarding unsaved changes also asks when the server has not yet answered the latest change.","result":"pass"}
- 2026-12-28 — implementation complete
