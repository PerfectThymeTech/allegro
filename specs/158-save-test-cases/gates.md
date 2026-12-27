---
feature: 158-save-test-cases
issue: 158
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 3
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 158-save-test-cases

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

- 2026-12-27 — agent decision (visual): the issue's images and one dialog read from source, turns, expectations and dataset to confirmation — it follows the order in which an editor checks a case
- 2026-12-27 — clarify round 1: 4 question(s) posted
- 2026-12-27 — correction: clarify round 1 has 3 questions (P158-C1), not 4; the question about renaming or archiving a dataset was dropped before it was published, because #130 left both out
- 2026-12-27 — resumed: clarify round 1; merged main (#443); scope compared with issue #158 and its links: unchanged since the specification, nothing approved yet
- 2026-12-27 — clarify round 1: 3 answered, 0 deferred (P158-C1 Q1: B, Q2: A, Q3: A) — decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from @marvinbuss's account, not his personal decisions: https://github.com/PerfectThymeTech/allegro/pull/451#issuecomment-8122433313
- 2026-12-27 — merged main (#436, account preferences); scope compared with issue #158, its links and the answers of round 1: unchanged
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — planned disabled increment (constitution X), not yet approved: both buttons need the v2 shell (#297) and the evaluation setting (#273), both off everywhere, so merging activates nothing. Proof: step 5 of quickstart.md. Undo: leave either unselected or revert. Deferred: the independent privacy and security review of saving test sessions, due before the evaluation setting is first switched on. Owner: @marvinbuss, who adds it to #273
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 1: 8 findings, none CRITICAL or HIGH, no SIZE. An independent agent reviewer rated F1 and F2 HIGH; rated MEDIUM and LOW here, because both need a rare coincidence and no entry is lost. All settled by the agent; spec, plan and tasks reopened
- 2026-12-27 — agent decision Q4 (F1, MEDIUM): recognize an own save with the existing wrote instead of an identical case — it can't mistake someone else's case for the own one or undo a removal, and still looks before saving again
- 2026-12-27 — agent decision Q5 (F2, LOW): if there is no room for "Test Lab saves", read again — another first save may just have taken the last place
- 2026-12-27 — agent decision Q6 (F3, MEDIUM): the dialog says that the words weren't stored in the record — the runtime keeps text conversations for a short time, so "never stored" would be wrong
- 2026-12-27 — agent decision Q7 (F4, MEDIUM): a conversation names the last agent of its record as "Last agent" — the record doesn't say whether that agent still answered
- 2026-12-27 — agent decision Q8 (F5, MEDIUM): exact types for the event that brings the turns, with a test — otherwise Reflex could log the text of a malformed event
- 2026-12-27 — agent decision Q9 (F6, MEDIUM): T001 also covers Retry, a pending audit record and too many turns — the spec names these cases and no existing test covers them in the dialog
- 2026-12-27 — agent decision Q10 (F7 and F8, LOW): the plan names the cost, and spec and ledger say that #273 already lists the deferred review — both were missing or outdated
- 2026-12-27 — correction: #273 already lists the deferred privacy and security review of this feature; nobody has to add it
- 2026-12-27 — clarify scan repeated after Q6, Q7 and Q10: no remaining questions; scope and answers of round 1 unchanged
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 2: 4 new findings, none CRITICAL or HIGH in the agent's rating, no SIZE; the independent reviewer rated F9 HIGH, but it needs a save that arrives after a refused second try and only the message would be wrong. Settled by the agent; plan and tasks reopened
- 2026-12-27 — agent decision Q11 (F9, MEDIUM): while an attempt without an answer is open, a refusal stays "unclear" — it could still arrive; the Datasets page does the same
- 2026-12-27 — agent decision Q12 (F10, LOW): an archived dataset ends the save and lets the editor choose another one, also after an unclear save — a link to an archived dataset opens nothing
- 2026-12-27 — agent decision Q13 (F11 and F12, LOW): research names the pages that use wrote correctly, and two clarification bullets have the required ending — wording only
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-27 — implementation approval posted as Q14 for the spec, plan and tasks at d5e523cf
- 2026-12-27 — approved for implementation: Q14 answered with A for the spec, plan and tasks at d5e523cf, including the look and the agent decisions Q4 to Q13. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows, not his personal decision: https://github.com/PerfectThymeTech/allegro/pull/451#issuecomment-8122929055
- 2026-12-27 — the approval covers the planned disabled increment: the independent privacy and security review moves to #273 and stays due before the evaluation setting is switched on. It covers neither merging nor switching anything on
- 2026-12-27 — direction for the checks of the tasks, same comment: ci.py check, the changed test files and the browser tests of the changed pages after each task, ci.py quick once at the end; CI runs the whole ci.py test on the finished work
- 2026-12-27 — resumed: T001; main has nothing new; scope compared with issue #158, its links and the approved design at d5e523cf: unchanged
- 2026-12-27 — T001 done: the dialog and its save, with the case form moved first. ci.py check passed, as did the 20 new state tests and the browser tests of the Datasets and Test Lab pages. The closed dialog is already mounted in Test Lab because the module check needs a user.
- 2026-12-27 — scope compared before T002: issue, approved design at d5e523cf and the diff since then agree, no new impact. The audio case form of 441 and the replay of 447 are not in main yet.
- 2026-12-27 — T002 done: the button in Test Lab reads the turns of the page when it opens the dialog. Checks on the working tree: ci.py check passed; the browser run of the changed test files and pages gave 171 passed. All unit tests of the management app gave 3258 passed and 3 failed because the unprepared checkout has no .web/postcss.config.js; ci.py quick at the end prepares its own workspace and has to show these three green
- 2026-12-27 — Deviation in T002: the keyboard journey was written before the code but not run before it, so it was not seen failing. Correction to T001: its commit a5ee7ca has a failing unit test of the Test Lab page, because ci.py check does not run the unit tests of the management app; the commit of T002 fixes it, and T003 runs these tests too
- 2026-12-27 — scope comparison before T003: the issue, the approved design at d5e523cf and the diff up to 6caaca4 agree. Every approved obligation is kept; T003 adds the conversation detail and the documentation within the approved scope. main has nothing new, and 441 is still not in it
- 2026-12-27 — T003 done: the new unit test and the browser steps for the conversation detail failed before the change, because the fields and the button were missing, and pass after it. The adapted heading check was not run before the change. Checks on the working tree: ci.py check passed; the browser tests of the changed files gave 15 passed, two of them only for pictures and not committed. Both buttons are where the images of the issue show them
- 2026-12-27 — Small addition in T003: the message after a save names the case, so it can not be read as a save of a conversation that is selected later. No design change
- 2026-12-27 — merged main with 441 (audio cases), which changed the case form that T001 had moved: its clip field, fixed channel and transcript label now sit in the shared form. The merge came after T003, because 441 was not on main at the fetches before T002 and T003. Passed on the merged code: mypy, ruff, 182 unit tests of the affected areas and the 11 browser tests of the Datasets page and of saving a case. The run of ci.py quick from before the merge was stopped, because it would have mixed two states
- 2026-12-27 — paused after T003 and the merge of main: session time budget. Still open on the merged code: ci.py check (started, but cut off after 100 seconds, so without a result), ci.py quick, the final scope comparison, the converge pass and CodeQL
- 2026-12-27 — resumed: final checks on the merged code and converge pass 1
- 2026-12-27 — final scope comparison: issue #158, its decided direction, the approved design at d5e523cf and the whole diff against main agree. Requirements, evidence and impacts are unchanged; spec, plan and data model are as approved, and in tasks.md only the ticks changed. One item lives elsewhere than planned: the flow facts of a conversation are fields of its timeline, which state/conversation_panel.py already cleared with the panel, so that file needed no edit
- 2026-12-27 — ci.py quick on the merged code failed in one unit test, test_a_detail_holds_only_what_the_panel_shows: T003 added agents, last agent, tools and outcome to the timeline and its run left out test_conversations_state.py. The exact comparison now lists these four approved values; 87 unit tests of the three affected files pass
- 2026-12-27 — checks on the merged code at 46bbdae: ci.py check passed; ci.py quick passed for backend and management; the 99 browser tests of the save, Datasets, Conversations and Test Lab pages passed; the local CodeQL run was skipped because its database is too large, so CodeQL is left to CI
- 2026-12-27 — implementation complete: T001 to T003 done; scope compared with issue 158 and the approved design at d5e523cf, unchanged
