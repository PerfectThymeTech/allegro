---
feature: 349-export-events
issue: 349
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 5
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 349-export-events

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

- 2026-12-28 — specified from issue #349
- 2026-12-28 — agent decision (visual): button at the right of the header as in the images of #133; short confirmation for success; limit and failure stay below the header — they ask the editor to act
- 2026-12-28 — clarify round 1: 3 question(s) posted as P349-C1
- 2026-12-28 — scope reassessed on resume: issue #349 unchanged, main has no new commits, diff holds only this directory; the answers narrow FR-002, FR-004 and FR-009 and add no impact, so the high-risk evidence stays
- 2026-12-28 — clarify round 1: 3 answered, 0 deferred (P349-C1 Q1: A, Q2: A, Q3: own answer): https://github.com/PerfectThymeTech/allegro/pull/496#issuecomment-8156700242. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0, and not as a personal decision of his. If a review objects that a person must decide, its thread is left to @marvinbuss
- 2026-12-28 — disabled increment exception (constitution X), given with Q3 and to be confirmed with the approval. Rationale: conversation records are off in every environment, so there is nothing to export; the export only reads conversations and appends an audit record. Undo: revert the change. Planned proof: with records off the runtime refuses the read, so tests show that a missing record client and a refused read leave the button disabled, and that a direct request then gives no file and writes no audit record; no setting or environment file changes. Deferred reviews: (1) an independent review agent that had no part in the design reviews security and privacy before records are on in int; (2) another person reviews both before other people or real callers use an environment with records. Owner: @marvinbuss; activation issue: #287. Pull request reviews are not deferred. Decided by Copilot under the standing instruction, not by @marvinbuss personally
- 2026-12-28 — agent decision Q4: the file holds the environment name that the page shows — it is what an editor recognizes
- 2026-12-28 — agent decision Q5: each conversation line keeps the stored fields unchanged and gets one extra field with names by agent and community id — nothing stored is renamed or repeated for each handover
- 2026-12-28 — agent decision Q6: an export fails after 60 seconds and each server runs one at a time — 1,000 long conversations take about 43 MB of a 1 GiB container, and page loads keep most of the runtime's parallel reads
- 2026-12-28 — agent decision Q7: the message adds 'Some may be missing.' — Q2 asks for it but gives no words
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created or updated
- 2026-12-28 — corrected the size behind agent decision Q6: a stored conversation is at most 32 KiB, so 1,000 make about 33 MB plus names, not 43 MB; the decision stays
- 2026-12-28 — tasks created or updated
- 2026-12-28 — tasks completed before the first analyze pass: every constrained field of data-model.md is now cited
- 2026-12-28 — analyze pass 1: 5 findings (0 CRITICAL, 0 HIGH, 3 MEDIUM, 2 LOW), all FRs covered by tasks; no size finding
- 2026-12-28 — agent decision Q8 (F1, MEDIUM): the no-content test uses the real RecordClient with a fake HTTP answer — the synthetic records of the tests skip the client's field check, so they can't prove it
- 2026-12-28 — agent decision Q9 (F2, MEDIUM): data-model.md says that an audit record can also exist when the role or the page is lost right after it was stored — it contradicted the plan and the spec's edge case
- 2026-12-28 — agent decision Q10 (F3, MEDIUM): the proof that the export is inactive also runs the existing test that records are off in every environment file, and the deferral ends if records are switched on before this merges — principle X wants every environment compared
- 2026-12-28 — agent decision Q11 (F4, LOW): one conversation reads 'Export ready: 1 conversation' and large counts read '1,000' — as the number on the page
- 2026-12-28 — agent decision Q12 (F5, LOW): the environment name in the file is empty if the console has none, and the role is checked again after waiting for another export — both were left open
- 2026-12-28 — analyze pass 2: 2 findings (0 CRITICAL, 0 HIGH, 0 MEDIUM, 2 LOW); the fixes of pass 1 hold
- 2026-12-28 — agent decision Q13 (F6, LOW): tests also cover a second click while an export runs and the last message going away after a filter change — the spec asks for both and no test was named
- 2026-12-28 — agent decision Q14 (F7, LOW): the largest files can fail to arrive on a slow connection, which the documentation will say — files expected in practice are about 2 MB, and a download endpoint would need a stored copy
- 2026-12-28 — analyze pass 3: no findings; 11 of 11 FRs covered by 3 tasks, every data model field cited, all links resolve, size within limits
- 2026-12-28 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-28 — approval question Q15 posted for the design at 232b43a
- 2026-12-28 — approved for implementation by marvinbuss (Q15: A, design at 232b43a), with the clarify answers and agent decisions Q4 to Q14: https://github.com/PerfectThymeTech/allegro/pull/496#issuecomment-8157435053. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), and not as a personal decision of his. It doesn't cover merging. If a review objects that a person must decide, its thread is left to marvinbuss
- 2026-12-28 — scope reassessed before T001: issue #349 and the approved design at 232b43a are unchanged; the merge of main (#483) brings live console drafts and no change to this scope. If records are switched on in int before this merges, the maintainer records the independent review here instead of the proof that records are off, and work goes on
- 2026-12-28 — T001 done: the new audit and log cases failed before the change and pass after it. The two unit test files pass. In tests/integration/test_audit_privacy.py one case fails (live composition, store_unavailable); it failed the same way before the change and is rechecked after ci.py quick. ci.py check passes
- 2026-12-28 — scope reassessed for T002: issue #349, the approved design at 232b43a and the diff agree; one new module, its wiring for v2 only and the threat row, nothing added to the scope. Records are still off in every environment
- 2026-12-28 — T002 done: the new tests failed before the module existed (import error) and 24 pass with it; the conversations state tests pass with the state module unchanged; the settings contract test still proves that records are off in every environment. ci.py check passes
- 2026-12-28 — scope reassessed for T003: issue #349, the approved design at 232b43a and the full diff agree; the page, its test application, browser cases and two documents, nothing added to the scope. Records are still off in every environment
- 2026-12-28 — T003 done: the new browser cases failed against the old page; the browser and unit test files of the export pass (36), ci.py check passes. The header matches the light image of issue 133; the dark image was not compared yet. As the approval comment says, ci.py quick runs once at the end, so its part of the check is still open
- 2026-12-28 — implementation complete: T001 to T003 pushed; ci.py quick follows in the converge pass
- 2026-12-28 — converge pass 1: scope reassessed against issue #349, the approved design at 232b43a and the full diff, unchanged. My own reading and an independent read-only review agent found one MEDIUM and two LOW points, fixed in the same pass as the approval comment asks: a dropped and restored connection ended an export without a message and hid the button; a limit or no-match message could appear under other filters; the test of a role lost between two pages had only one page
- 2026-12-28 — converge pass 1 fixes: four new cases in tests/unit/test_conversation_export.py failed against the module of T002 and pass with the fix; the role test now reads 120 conversations and stops after the first page. The file passes with 29 tests
- 2026-12-28 — converge pass 1, not completed: ci.py quick was too slow for this session and was stopped in its backend half, so its tests ran split over four processes. All management quick tests pass (4344) after one fix in 966809f: two tests in tests/unit/test_time_source.py failed because a new file that writes or exports a time must be listed there with its reason; the export is listed, its times are in UTC. Three of four backend parts pass (1018), the fourth had not finished; this feature changes no backend file
- 2026-12-28 — on 966809f ci.py check passes (1504), as do the browser cases of the page (12) and the export, audit, log and audit privacy tests (146, with the frontend folder that quick creates). The header also matches the dark image of issue 133. Open: a complete quick run, then the comparison and its record. Foundation CI was cancelled on 60c3b5f and on the two heads before it, so it proves nothing yet
- 2026-12-28 — paused in converge after pass 0: session time budget
- 2026-12-28 — resumed: comment 8158946426 with three points of an independent review (https://github.com/PerfectThymeTech/allegro/pull/496#issuecomment-8158946426). Main has nothing new
- 2026-12-28 — scope reassessed: issue #349 is unchanged, but the comment changes the approved design at 232b43a: FR-003 gets a limit of 10 MB and one message for both limits, FR-004 says as the runtime returns it, a conversation that tested a draft gets unknown names without a lookup, and the first deferred review is done. No new impact; all approved evidence stays required. The spec change reopens every gate; T001 to T003 stay ticked because their code is on this branch, T004 is new
- 2026-12-28 — clarify passed: a fresh scan of the changed spec found no question; the comment settles every changed point
- 2026-12-28 — agent decision Q16: 10 MB means 10,000,000 bytes for the lines of the conversations together, without the first line, which adds a few hundred bytes. The comment says to stop as soon as the lines are larger
- 2026-12-28 — analyze pass 4 on the changed design: 1 finding (0 CRITICAL, 0 HIGH, 0 MEDIUM, 1 LOW), fixed without a choice to make: scenario 1 of US1 and SC-002 still promised a file for any 1,000 conversations
- 2026-12-28 — analyze pass 5: no finding. T004 covers the changed FR-003 and FR-004 and the new edge case; the wording of T001 to T003 is unchanged and still fits; 11 of 11 FRs covered by 4 tasks
- 2026-12-28 — approved for implementation at 828c87d by the comment of the account of marvinbuss: https://github.com/PerfectThymeTech/allegro/pull/496#issuecomment-8158946426. It doesn't use the word approve. It names each change of the design (names of drafts, 10 MB and the message, the documents, the reason of the deferral) and orders it to be made and the converge pass to be finished, so it is recorded as the approval of exactly these changes, with everything approved before at 232b43a. Agent decision Q16 is new and is named in the reply to the comment. The comment doesn't say who decided it. It doesn't cover merging
- 2026-12-28 — deferral updated as the comment asks: the review agent had no part in the design or the code and read 60c3b5f for security and privacy; its result is in https://github.com/PerfectThymeTech/allegro/issues/287#issuecomment-8158947566. The export can be used in int by one person with made-up data and with records on, so records may go on there before this merges. The review by another person stays due before other people or real callers use an environment with records; owner marvinbuss, issue #287
- 2026-12-28 — T004 done: before the change the new tests failed (a test on a draft gave no file, an export of 40 MB read all ten pages, the old message), after it all 32 export tests pass
