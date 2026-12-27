---
feature: 143-conversation-timeline
issue: 143
awaiting: agent
clarify: passed
clarify_rounds: 2
plan: done
tasks: done
analyze: passed
analyze_passes: 4
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 143-conversation-timeline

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

- 2026-12-27 — agent decision (visual): table left, panel right, panel below the table on narrow screens; no diagram — follows the issue's images
- 2026-12-27 — clarify round 1: 4 question(s) posted (P143-C1)
- 2026-12-27 — scope reassessed on resume: issue #143 unchanged, main has nothing new, the diff holds only this directory; the answers narrow FR-003, FR-006 and FR-007 and add no impact, so the high-risk evidence stays
- 2026-12-27 — clarify round 1: 4 answered, 0 deferred (P143-C1 Q1-Q4: A): https://github.com/PerfectThymeTech/allegro/pull/428#issuecomment-8112682184. Posted from @marvinbuss's account; decided by Copilot under his standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal decision by him
- 2026-12-27 — agent decision Q5: a handover always names the agents it went from and to; without a known community the receiving agent takes its place — the editor can then check the route in every case
- 2026-12-27 — agent decision Q6: a running conversation shows its start without a length — the record has none, and the timeline says 'Still running'
- 2026-12-27 — agent decision Q7: rows lose their own tab stop for the list of all agents; it stays in the tooltip and for screen readers — up to 50 stops would lie between a row and the panel, which names every handover
- 2026-12-27 — disabled increment exception (constitution X), requested with Q1 and to be confirmed with the approval. Rationale: v2 is off in every environment and the panel only reads and stores nothing. Undo: leave v2 unselected or revert. Planned proof: the existing tests that no selection or an invalid one gives the legacy shell, that no checked-in environment selects v2 and that the legacy composition has no conversations service. Deferred review: independent security review of the single events, names and conversation id that testers newly see, due before v2 is first switched on or any affected live operation, whichever comes first. Owner: @marvinbuss; activation issue: #297. Pull request reviews are not deferred. Decided by Copilot under the standing instruction, not by @marvinbuss personally
- 2026-12-27 — clarify round 2: fresh scan after the answers and agent decisions Q5 to Q7 found nothing left to ask
- 2026-12-27 — plan created: server-side entries from one record read, two state files and one drawing file, three small fixes from the review of #366
- 2026-12-27 — tasks created: four, one commit each
- 2026-12-27 — analyze pass 1 at 2fe248a: 3 MEDIUM and 3 LOW findings, no CRITICAL or HIGH. F5 (T002 didn't cite Entry.Time) is LOW, because the task cites FR-003, which sets the format of the times
- 2026-12-27 — agent decision Q8 (F2, MEDIUM): after Retry the focus moves to the panel - the button disappears, so the focus would be lost
- 2026-12-27 — agent decision Q9 (F3, MEDIUM): a record that is gone is announced like a failed read - the focus stays in the table, so a screen reader user wouldn't notice it
- 2026-12-27 — agent decision Q10 (F1, MEDIUM; F4 to F6, LOW): correct four mistakes in plan and tasks - besides Conversations only Datasets uses the shared table, T002 needs the synthetic records, and two references were missing
- 2026-12-27 — analyze pass 2 at 986d2b1, with an independent review of the design against the code: the fixes of pass 1 hold; 1 HIGH (F8), 2 MEDIUM (F7, F9) and 1 LOW (F10). The review rated F7 HIGH; it is MEDIUM here, because it needs a click in the moment when the list is replaced, and the marked row and the panel still agree
- 2026-12-27 — agent decision Q11 (F7, MEDIUM): a row key is never used twice in a tab, so a late click on a replaced row changes nothing - otherwise it opens the conversation that took its position
- 2026-12-27 — agent decision Q12 (F9, MEDIUM; F10, LOW): T001 names the keyboard tests that the new tab stop changes, and T004 checks the page's one message for a selection - T001 couldn't be green, and a browser test can't prove what a screen reader says
- 2026-12-27 — analyze pass 3 at 0c734ec: the fixes of Q11 and Q12 hold; F8 (HIGH) is the only finding left
- 2026-12-27 — analyze pass 3: 1 finding posted as question Q13 (P143-A1)
- 2026-12-27 — scope reassessed on resume: issue #143 unchanged, main has nothing new, the diff holds only this directory; the answer to Q13 narrows the design to FR-012 and adds no impact, so the high-risk evidence stays
- 2026-12-27 — analyze pass 3: Q13 answered with A for F8, HIGH (P143-A1): https://github.com/PerfectThymeTech/allegro/pull/428#issuecomment-8112995773. Posted from @marvinbuss's account; decided by Copilot under his standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal decision by him. The question is at https://github.com/PerfectThymeTech/allegro/blob/d082ae1/specs/143-conversation-timeline/questions.md
- 2026-12-27 — plan and tasks updated for Q13; spec unchanged
- 2026-12-27 — analyze pass 4 at 26b262e: the fix for F8 holds, no new findings; all 17 requirements have a task
- 2026-12-27 — analyze passed after 4 passes at 26b262e; waiting for approval (Q14)
- 2026-12-27 — approved at 26b262e with agent decisions Q5 to Q12 (Q14: A): https://github.com/PerfectThymeTech/allegro/pull/428#issuecomment-8113329231. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from the account of marvinbuss, as constitution principle XI allows since version 8.1.0; not a personal decision by him. Merging and switching v2 on are not covered
- 2026-12-27 — deferral confirmed with the approval, also decided by Copilot under the standing instruction: the independent security review of what testers newly see waits until #297 and must be done before v2 is first switched on or used live; marvinbuss adds the entry there
- 2026-12-27 — scope reassessed before T001: issue #143 unchanged, main has nothing new, the diff holds only this directory and the design is unchanged since 26b262e; the high-risk evidence stays. As the approval asks, each task runs ci.py quick, its test files and the browser tests of the pages involved; CI runs the whole ci.py test
- 2026-12-27 — T001 done: revisions are read once for readers at the same moment, a suggestion keeps its meaning when the list refreshes, and the table's scroll area is a named tab stop. The three new unit cases and the browser test at 320 px failed without the change and pass with it. Passed: the management part of the quick tests, the page's unit tests, and the browser tests of Conversations, Datasets and the shared display components. The backend part of the quick tests was stopped after several minutes; it runs on its own, and no backend file changed
- 2026-12-27 — scope reassessed before T002: issue #143 and the approved design are unchanged, the diff holds only this directory and T001; the high-risk evidence stays
- 2026-12-27 — T002 done: one module turns a record into the panel's texts, and the service returns them after the role check, or says that the record is gone or can't be read. The new cases failed first because the module and the methods were missing; the three test files pass now. Quick tests: the management part passes, and so does the backend part, also the one missing from T001. ci.py check found one type error in the log event and nothing else; it is corrected and the type check, Ruff and the three test files pass again. The whole check runs again with T003
- 2026-12-27 — scope reassessed before T003: issue #143 and the approved design are unchanged, the diff holds only this directory, T001 and T002; the high-risk evidence stays
- 2026-12-27 — T003 done: the six new state tests failed because the selection was missing, and five of six Conversations browser tests failed on the old page because its rows could not be selected. With the change the 82 tests of the task pass, management quick passes (3538) and the whole ci.py check passes, which also covers T002 after its type fix. Backend quick was not repeated because no backend file changed; ci.py test is left to CI. The panel was compared with the images of the issue in both themes; the four values are in two columns like the other tiles
- 2026-12-27 — scope reassessed before T004: the issue, the design approved at 26b262e and the diff after T003 agree; Copy id adds no read, no endpoint and no new data for the browser. No gate reopens
- 2026-12-27 — T004 done: the keyboard journey failed first because the page had no Copy id. With it all 8 Conversations browser tests pass in both themes, the unit file passes (52), management quick passes (3539) and the whole ci.py check passes. Backend quick was not repeated because no backend file changed; ci.py test is left to CI. A screenshot of the refused copy shows the id to copy by hand
- 2026-12-27 — scope reassessed after all four tasks: issue #143, the design approved at 26b262e and the full diff to main at 95d63a1 agree; only the checkboxes in tasks.md changed since the approval, and nothing lies outside the four tasks. CodeQL reports no alert
- 2026-12-27 — implementation complete
- 2026-12-27 — converge pass 1 started and not completed, so it is not counted: the state, service and timeline modules were read against the spec at 95d63a1 and showed no gap; the panel, the tests and the docs still have to be compared. The browser tests of Datasets and test_display.py and the backend quick part were started for this pass and stopped unfinished, so they are no evidence; the next pass runs them again
- 2026-12-27 — paused in converge after pass 0: session time budget
- 2026-12-27 — resumed: converge pass 1. Merged main at 17c2a99 (harness 2.3.0, notifications, traffic cards, browser tests in their own job). Two table rows in docs/security.md and docs/testing.md conflicted; both sides are kept. Scope reassessed: issue #143, the design approved at 26b262e and the diff to main agree, only checkboxes in tasks.md changed, no gate reopens
