---
feature: 159-test-lab-replay-compare
issue: 159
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
updated: 2026-12-27
---

# Gate ledger: 159-test-lab-replay-compare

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

- 2026-12-27 — specification created from issue #159
- 2026-12-27 — agent decision (visual): buttons at the end of the Trace tab, comparison in place of the conversation, original left and replay right, one below the other when narrow — the issue's image shows the buttons there, and two columns need the wide card
- 2026-12-27 — clarify round 1: 2 question(s) posted (presentation P159-1)
- 2026-12-27 — resumed: clarify round 1 answers. Scope compared: issue #159, its linked decisions, the spec and the full diff are unchanged since the round was posted (feature artifacts only, no product code), so nothing is reopened
- 2026-12-27 — clarify round 1: 2 answered, 0 deferred. P159-1 Q1-Q2: A, decided by Copilot under @marvinbuss's standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from his account (https://github.com/PerfectThymeTech/allegro/pull/447#issuecomment-8119564256); not a personal decision by him. The same comment confirms the points under Good to know and gives directions for the plan
- 2026-12-27 — agent decision Q3 (clarify, FR-010): New session, Revision and Voice are off with a reason while a comparison is shown — they would end or replace the session behind it
- 2026-12-27 — agent decision Q4 (clarify, FR-009): a caller turn above 4 KiB isn't sent, its place says so, and the replay goes on — several spoken parts can exceed the existing message limit
- 2026-12-27 — agent decision Q5 (clarify, FR-008): agents and tools are compared only when the steps of both turns are complete, otherwise the turn says so; a voice answer without an agent counts as no agent — incomplete steps would mark differences that don't exist
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan written: replay as a second text test in the page, one pairing function, no runtime change; Enhanced (X), privacy and page owner reviews due or deferred with the approval
- 2026-12-27 — analyze pass 1: 3 findings (F1, F2, F3; all LOW), no CRITICAL or HIGH
- 2026-12-27 — agent decision Q6 (F1, LOW): the three tasks form one phase for US1 and US2 — both stories share the replay, and the size check needs a phase
- 2026-12-27 — agent decision Q7 (F2, LOW): the turn that was waiting at Stop says that it was stopped, later turns say Not replayed — it was reached, so FR-009 doesn't cover it
- 2026-12-27 — agent decision Q8 (F3, LOW): T002 also traces FR-011, and T001 names the existing test that refuses a draft with an owner — no second test for the same rule
- 2026-12-27 — analyze pass 2 on 1da1631f: no findings; 3 tasks in 1 phase, within the size limits
- 2026-12-27 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-27 — approval asked as the single question Q9, with the deferral of the privacy and page owner reviews to #298
- 2026-12-27 — Q9 answered A with 299: spec, plan and tasks at ce1d2ac8 approved for implementation, with the visual decision and agent decisions Q3 to Q8. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from the account of marvinbuss, as principle XI allows since version 8.1.0; not a personal decision of his (https://github.com/PerfectThymeTech/allegro/pull/447#issuecomment-8121504303). The place of the deferred reviews in the plan changes from 298 to 299 as part of this approval
- 2026-12-27 — deferred with this approval, decided the same way: privacy and management page owner reviews to 299. marvinbuss owns both. Rationale: only the Test Lab page of v2 has the buttons, no environment selects v2, and the change can be reverted. Due before v2 is first switched on (297) or any affected live work. Merging and switching on are not covered
- 2026-12-27 — resumed: T001. Scope compared: issue 159, its linked decisions, the approved design and the full diff are unchanged (feature artifacts only, no product code); main merged at cf7fc65 without changes to Test Lab, so nothing is reopened. As directed, each task is checked with ci.py check, the changed test files and the Test Lab browser tests, and ci.py quick runs once at the end; CI runs the whole test suite
- 2026-12-27 — T001 done: the browser tests of the pairing and the replay failed first because the code was missing, and pass now with all existing Test Lab browser tests (88 passed). The unit tests of the state were written after its code, so they were not seen failing first; instead three guards were removed one at a time and each removal made them fail. The unit files of the replay, revision and session state pass (39 passed)
- 2026-12-27 — T001 placement: the page already passes the replay state to its script, because the module check accepts no state that nothing uses. Buttons and rendering follow in T002. Nothing is reopened
- 2026-12-27 — scope before T002: the issue, the approved design and the pushed diff of T001 were compared. Nothing changed in scope
- 2026-12-27 — resumed: T002. The previous session pushed the code of T002 without its result, tick or pause entry, because its time ran out. Scope compared: issue 159, its linked decisions, the approved design and the full diff are unchanged. main merged at 9d418da with the time zone and density settings of 436, whose changes to the revision picker and the page were kept in two small conflicts. Nothing is reopened
- 2026-12-27 — T002 done: the new page tests failed first on the code of T001 because the buttons did not exist. They then found two defects, both fixed: focus did not return after cancelling, and Replay as text stayed on after the draft had changed. On the final code all 92 browser tests of Test Lab pass (79 existing ones without a change, 13 of the replay), as do the unit files of the page parts, security and settings (157 tests), the unit file of the replay state and ci.py check
- 2026-12-27 — T002 corrections on the way: nine existing browser tests failed while the buttons sat inside the trace, so they stand beside it in the same tab and the trace stays as it was. One existing unit test counts the parts of the page, so both dialogs share one place in it. A full unit run in the checkout rewrote the frontend lock; it was restored and nothing of it is committed, and later runs used the disposable workspace of ci.py
- 2026-12-27 — T002 placement: the draft is also read every 15 seconds after a voice session on a draft, so the reason beside Replay as text stays true. Both buttons are off while a comparison is shown. After 436 the version choice uses the shared time display with the zone, and spacing uses the density tokens; the comparison shows no times. Nothing is reopened
- 2026-12-27 — scope before T003: the issue, the approved design and the pushed diff of T001 and T002 were compared. Nothing changed in scope
- 2026-12-27 — T003 done: the guide, the design with its flow and the testing page describe the replay, its limits and what is stored. ci.py check passes. The validation steps were followed once through the automated tests, not by hand in a deployed console: steps 2 to 5 and 7 with the 92 browser tests, step 6 also with the server tests of frozen drafts and permits, step 9 with the settings and page registry tests (115 tests passed). For step 8 the page was looked at in both themes at 1280 px and in light at 320 px; not at 1440 px. The whole ci.py test was left to CI as the approval says
- 2026-12-27 — implementation complete: the final diff was compared with the issue and the approved design. All three tasks are done and nothing changed in scope
