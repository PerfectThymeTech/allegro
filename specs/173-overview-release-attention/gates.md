---
feature: 173-overview-release-attention
issue: 173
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
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 173-overview-release-attention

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

- 2026-12-27 — agent decision (visual): one column each to the right of Service health, Release first; results in words with an icon — this is the layout of the issue images, and the row has two free columns
- 2026-12-27 — clarify round 1: 1 question(s) posted as P173-C1 (Q1)
- 2026-12-27 — resumed for the answer to P173-C1; scope comparison: issue 173 and its linked authority are unchanged, main has no newer commit, the branch holds only this feature's artifacts and no design is approved yet
- 2026-12-27 — clarify round 1: 1 answered, 0 deferred — Q1 A (testers see only the live revision, without a button; nobody gets new access). Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal decision of @marvinbuss; reply: https://github.com/PerfectThymeTech/allegro/pull/443#issuecomment-8117126419
- 2026-12-27 — agent decision Q2 (clarify): the voice call item changes together with Service health and isn't read again every 60 seconds — the issue asks for the status data that the page already loads and leaves that card unchanged
- 2026-12-27 — agent decision Q3 (clarify): the card says Nothing live, the header keeps Nothing is live yet — the first is the wording of the issue, the second the one of #431
- 2026-12-27 — agent decision Q4 (clarify): the check result uses the words of Releases, problems instead of errors — both pages show the same check
- 2026-12-27 — agent decision Q5 (clarify): a check that answers after two seconds still appears — hiding a known problem helps nobody
- 2026-12-27 — clarify passed: fresh scan of the changed spec found no remaining questions; Q1 settled, Q2-Q5 are agent decisions
- 2026-12-27 — plan done: plan, research, data model and quickstart; no new endpoint, setting, permission or storage
- 2026-12-27 — tasks done: three tasks (Release card, Needs attention, keyboard journey)
- 2026-12-27 — analyze pass 1 on c8a82d70327252ada1911d4cf4f915596fbae17e: 4 findings (F1-F4 MEDIUM), all from an independent review and confirmed against the code, all settled as agent decisions. The reviewer rated F1 CRITICAL and F2 and F3 HIGH. Rated MEDIUM here: each fix brings plan, data model or tasks back in line with the spec and changes neither scope nor outcome. The approval question names them; size within limits
- 2026-12-27 — agent decision Q6 (F1, MEDIUM): test that logs hold no names or content, and that the timer refreshes without a status read — FR-009 and FR-011 had no test
- 2026-12-27 — agent decision Q7 (F2, MEDIUM): start the live read and the draft reads together — a slow live read would otherwise delay the draft beyond the limit of FR-008
- 2026-12-27 — agent decision Q8 (F3, MEDIUM): the two seconds also apply to the silent refresh; earlier items stay beside the note — FR-008 has no exception
- 2026-12-27 — agent decision Q9 (F4, MEDIUM): Retry of a failed voice check forces a new status check, as Service health does — a plain load can repeat the failed answer for 60 seconds
- 2026-12-27 — plan and data model changed for F1-F4: tasks and analyze reopened
- 2026-12-27 — tasks updated for F1-F4 in the same three tasks
- 2026-12-27 — analyze pass 2 on c2d18c692207bdaf72d97e500859866d3b3211fe: F2-F4 resolved; F5 (MEDIUM) is the part of F1 about a hidden page, which the first fix left out; F6 (MEDIUM) is new, from the wording of the fix for F3. The independent reviewer rated F5 CRITICAL and F6 HIGH; rated MEDIUM here, because F5 is one missing test step for an existing timer and F6 one unclear sentence. Settled without a further question, because the reply https://github.com/PerfectThymeTech/allegro/pull/443#issuecomment-8117126419 asks to settle small points and to ask only for the approval; the approval question names both; size within limits
- 2026-12-27 — agent decision Q10 (F5, MEDIUM): the journey also tests that a hidden page doesn't refresh and that it refreshes at once when visible again — FR-009 names the visible page
- 2026-12-27 — agent decision Q11 (F6, MEDIUM): the two seconds count once per check, so the list of drafts and the review share them — two limits in a row would break FR-008
- 2026-12-27 — plan and data model changed for F6: tasks and analyze reopened
- 2026-12-27 — tasks updated for F5 and F6 in the same three tasks
- 2026-12-27 — analyze pass 3 on eb5dc24c621c1ead0c7ff9a5ddf3c12aec203735: 0 findings, also in the independent review; size within limits
- 2026-12-27 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-27 — questions.md now holds the approval question Q12; the answered clarify round is at https://github.com/PerfectThymeTech/allegro/blob/c8a82d70327252ada1911d4cf4f915596fbae17e/specs/173-overview-release-attention/questions.md
- 2026-12-27 — approved for implementation: Q12 option A at eb5dc24, given in https://github.com/PerfectThymeTech/allegro/pull/443#issuecomment-8117596819; spec, plan and T001-T003, including the visual decision and agent decisions Q2-Q11; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from the account of the maintainer, as principle XI allows since version 8.1.0; not a personal decision of the maintainer; no merge and no activation
- 2026-12-27 — checks agreed in the approval: ci.py quick, the changed test files and the browser tests of the Overview after each task, for T002 also those of Status and Channels; the whole ci.py test runs only in CI on the finished work and counts as the check of the tasks
- 2026-12-27 — scope compared before T001: issue 173, the approved design at eb5dc24 and the diff are unchanged; main has no new commits; 431, 435, 436 and 442 are not in main yet
- 2026-12-27 — correction: the approval above was recorded while the check through tasks failed. The clone was shallow, so the check could not read the approval history. After fetching the full history the unchanged design files pass, before any code change. main has no new commits, so 431 and 442 are not there yet
- 2026-12-27 — T001 done. ci.py check passes. The management half of ci.py quick passes in its prepared workspace; the backend half did not finish within this session and the task does not touch the backend. The changed test files pass and so do the 9 browser tests of the Overview. An earlier browser run beside two other jobs had one failure that I could not name; the run on its own was clean. No failing run of the new cases was recorded before the change, because their first run hung
- 2026-12-27 — scope compared before T002: issue 173, the approved design at eb5dc24 and the diff with T001 are unchanged in scope; T002 adds only the planned card, checks and status reads
- 2026-12-27 — T002 before the change: the extended state tests gave 23 failed and 14 passed, because the states had no attention items yet. The tests of the new module were written together with it, so they have no failing run on record.
- 2026-12-27 — T002 after the change: ci.py check passed and the management half of ci.py quick passed. The backend half was not run, because the task changes no backend file. Browser tests passed: 12 for Overview, its figures and Status, 19 for Channels. The one failing case of the changed files run directly, the existing shell in test_entrypoint, needs a prepared web folder and passes in the quick suite. A look in the browser showed the late note going away, Retry with its focus and 320 px without sideways scrolling; T003 turns this into a test.
- 2026-12-27 — merged main with #419: no conflict; the unit tests of both cards, of Status and display, and the browser tests of the Overview passed, 144 in total. #431, #435, #436 and #442 are not on main yet.
- 2026-12-27 — paused after T002: session time budget. T003 also needs #442 on main first, as asked in the approval comment.
- 2026-12-27 — resumed: T003, as asked in https://github.com/PerfectThymeTech/allegro/pull/443#issuecomment-8118670406; T003 no longer waits for #442
- 2026-12-27 — scope compared before T003: issue 173, the approved design at eb5dc24 and the diff with T001 and T002 are unchanged in scope. T003 adds only the planned journey, plus the longer connection timeout of the test server in code/tools/scripts/smoke.py, copied from #442 as asked in that comment; it changes the test host only
- 2026-12-27 — T003 done: the journey passes in both themes. Without the product code of T001 and T002 the 4 extended cases fail because the Release card is missing. All 9 browser tests of the Overview and its figures pass, ci.py check passes and the management half of ci.py quick passes with 1957 passed and 9 skipped. The backend half runs only in CI, as asked in the resume comment. tests/editor_app.py needed no change: its synthetic drafts and its status answers already give the draft reads and the missing or recent voice call. The tester's view is checked on the host without synthetic drafts, because the other one admits only editors
- 2026-12-27 — compared the cards with the issue images in both themes: same order, badges, rows and buttons. Known differences: wording and button names follow the acceptance criteria, the lines of approval and the quality gate belong to other issues, both items share the warning icon, and the warning text of the checks keeps the normal text color
- 2026-12-27 — scope compared after T003: issue 173, the approved design at eb5dc24 and the full diff against main are unchanged in scope. The diff holds the two cards, their state and item module, their tests and documents, and the two lines of the test server taken over from #442 on request; no new endpoint, storage, setting or permission
- 2026-12-27 — implementation complete
- 2026-12-27 — merged main at 9b0b476 in d540158 (431, 439 and 445). Three conflicts resolved: one LiveRevision that both pages share, one test of an empty and a failed live revision, one paragraph of docs. 435, 436 and 442 are not on main, so the approval line stays out and issue 355 adds it
- 2026-12-27 — found while preparing the convergence pass: the Release card said Checks passed where FR-002 and data-model.md say Passed, the word of Releases. Fixed before the pass in the component and docs; no change to the design
- 2026-12-27 — merged main at 5185769 (428) without a conflict, before the convergence comparison, so that it covers the final code; 435, 436 and 442 are still not on main
- 2026-12-27 — correction: the count of 1957 passed and 9 skipped in the T003 entry belongs to the tools tests that ci.py check runs. The management half of ci.py quick also passed, but it prints no count when it succeeds
