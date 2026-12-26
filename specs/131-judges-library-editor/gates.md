---
feature: 131-judges-library-editor
issue: 131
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
converge: in-progress
converge_passes: 1
converge_gap_passes: 1
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 131-judges-library-editor

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Don't mark a gate as passed
on the human's behalf.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |
| `review_rounds` | Rounds of automated review triage on the pull request (decisions are in the PR's triage summary comments) |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-26 — scope: high-risk (intent, interaction, privacy); new feature, compared with issue 131 and specs/119
- 2026-12-26 — clarify round 1: 7 question(s) posted
- 2026-12-26 — resumed: ingested clarify answers for P131-C1; scope compared with issue 131, 119 and the full diff, unchanged
- 2026-12-26 — clarify round 1: 7 answered, 0 deferred (posted by the Copilot app from @marvinbuss's account under his standing instruction in issue 176)
- 2026-12-26 — agent decision Q8 (LOW): the starter set adds nothing while the model name can't be read — no half set is left behind
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan done: one page module, one state module, count through badge_provider, no new helper, setting or API
- 2026-12-26 — proposed deferral, not yet granted: independent privacy review of the editor's name and ID goes to #273 (owner @marvinbuss, other reviewer to be named). Reason: Constitution X, disabled increment. Inactive: no environment selects the v2 console or sets CALLER_EVALUATION_STORAGE. Undo: revert the pull request or leave the setting off. Planned proof: state tests without the setting, required CI. Until the review: no switching on, no grant, no stored judges
- 2026-12-26 — tasks created or updated
- 2026-12-26 — analyze pass 1 at 980d762: 0 CRITICAL, 0 HIGH, 3 MEDIUM, 1 LOW; tasks reopened for the fixes
- 2026-12-26 — agent decision Q9 (F1, MEDIUM): T005 collects the proof that the page is off in every environment — constitution X needs it before merge
- 2026-12-26 — agent decision Q10 (F2, MEDIUM): the data model offers the current version for an archived judge too — FR-010 says so
- 2026-12-26 — agent decision Q11 (F3, MEDIUM): T004 tests that New judge asks before typed text is lost — FR-011 needs it
- 2026-12-26 — agent decision Q12 (F4, LOW): the data model names the limits of a judge's name — New judge asks for it
- 2026-12-26 — tasks created or updated
- 2026-12-26 — analyze passed after 2 pass(es) at 8d0ed95: no findings; waiting for approval
- 2026-12-26 — approval question Q13 posted, with agent decisions Q8 to Q12 and the proposed deferral to #273
- 2026-12-26 — resumed: approval answer ingested; scope compared with issue 131, 119, the approved design at 8d0ed95, main at 38435e8 and the full diff, unchanged
- 2026-12-26 — approved for implementation by @marvinbuss personally: spec, plan and tasks at 8d0ed95 (https://github.com/PerfectThymeTech/allegro/pull/357#issuecomment-8088026680). Doesn't cover merging or switching anything on
- 2026-12-26 — deferral granted by @marvinbuss personally (https://github.com/PerfectThymeTech/allegro/pull/357#issuecomment-8088026680): independent privacy review of the editor's name and ID, stored with each judge version, goes to #273; he names a reviewer other than himself later. Until then nobody switches the evaluation setting on, grants access to its containers or stores judges in an environment
- 2026-12-26 — clarify answers Q3 and Q5 to Q7, the count as the last number read and no new diagram confirmed by @marvinbuss as his own (https://github.com/PerfectThymeTech/allegro/pull/357#issuecomment-8088026680). Q8 to Q12 stay agent decisions by Copilot: contained in the approved design, not confirmed one by one
- 2026-12-26 — implement session: T001–T003 (Phase 1)
- 2026-12-26 — scope for T001: issue #131, comment 8088026680 and the approved spec, plan and tasks (8d0ed95) compared with the diff to main; unchanged. Code changes only in the page, its state, page_registry.py, the listed tests and docs
- 2026-12-26 — T001 done: 8 state tests, the page-list and frame tests, the first browser test and ci.py check pass. The container image tests were skipped here (no image) and run in CI
- 2026-12-26 — scope for T002: approved design, comment 8088026680 and the pushed T001 diff compared; unchanged
- 2026-12-26 — T002: state tests failed first (no draft or save), now 18 pass; the browser journey with save, conflict and leaving passes; ci.py check exits 0; viewed in light and at 320 px in dark
- 2026-12-26 — scope for T003: approved design and the pushed T002 diff compared; unchanged
- 2026-12-26 — T003: the two gate tests failed first (no gate switch; a model judge's gate was stored), now 22 state tests pass; the browser journey with the gate passes; ci.py check exits 0; viewed in light and at 320 px in dark
- 2026-12-26 — Phase 1 recheck: a raw 13px font size on the Judges page replaced with the fs-13 token; typography, state and browser tests and ci.py check pass. Ten health, entrypoint, settings and security tests fail here for a missing .web/postcss.config.js and fail the same way on main
- 2026-12-26 — paused after T003: Phase 1 done
- 2026-12-26 — resumed: T004; scope compared with issue 131, comments 8088026680 and 8088823039, the approved design at 8d0ed95 and the full diff to main at 38435e8, unchanged. Foundation CI for ee26a56 was cancelled while its jobs were queued; none ran a step
- 2026-12-26 — implement session: T004–T005 (Phase 2)
- 2026-12-26 — scope before T004: unchanged against the issue, the approval of 8d0ed95 and the full diff; 12 new state tests fail because the T004 handlers don't exist yet
- 2026-12-26 — T004 done: 34 state tests and both browser tests pass, also ci.py check; full unit and contract run: 2857 pass, 10 fail for the missing .web/postcss.config.js in this sandbox, the same ten as in the last session
- 2026-12-26 — scope for T005: issue 131, comments 8088026680 and 8088823039, the approved design at 8d0ed95 and the full diff to main at 38435e8 compared; unchanged
- 2026-12-26 — T005 done: the keyboard journey passes in light at 1280 px and in dark at 320 px with the axe and contrast checks; it needed no change to the page. All 4 browser tests and ci.py check pass; unit and contract run: 2857 pass, the same 10 fail for the missing .web/postcss.config.js in this sandbox
- 2026-12-26 — off everywhere (constitution X): CALLER_EVALUATION_STORAGE is in no file under code/infra or .github, and test_application_settings_contract.py passes with that rule; the diff to main in code/infra is empty; the released legacy console has no judges page. int.tfvars.json names an evaluation storage account, already on main, but nothing passes it to the application
- 2026-12-26 — implementation complete
- 2026-12-26 — scope before converge pass 1: issue 131, comments 8088026680 and 8088823039, the approved design at 8d0ed95 and the full diff to main at 38435e8 compared; unchanged
- 2026-12-26 — converge pass 1 (full, initial; code 3335ea0, base 38435e8, tree 128cfd8, approval 045c513): 66 of 66 keys checked, all requirements, scenarios, plan decisions, tasks and principles. One gap, F1 (MEDIUM, partial, FR-013): with unsaved text in the open judge, Add the missing ones adds nothing and says nothing, because add_starters returns early on dirty; reproduced with a state test that wasn't committed: 2 judges stay 2. Same outcome as T004, so T004 is reopened; next=repair
- 2026-12-26 — checks for pass 1, all local and full: judges state and browser tests 38 pass; frame and live composition tests 55 pass; ci.py check exit 0; unit and contract tests pass in ci.py's own workspace. The ten that failed in the checkout only lacked the generated .web/postcss.config.js that this workspace creates. CodeQL: no alerts
- 2026-12-26 — T004 reopened for F1: first a failing state test (stop the starter set after two, type into the open judge, add the missing ones; expect five judges and the typed text kept), then the fix in state/judges.py; afterwards a fresh full converge pass
- 2026-12-26 — paused in converge after pass 1: the repair of T004 waits for a fresh session, because this one already implemented tasks
- 2026-12-26 — resumed: T004; scope compared with issue 131, comment 8089560076, the approved design at 8d0ed95 and the full diff to main at 38435e8, unchanged; main has nothing new to merge
- 2026-12-26 — implement session: T004 (Phase 2, reopened for F1)
- 2026-12-26 — T004 done again (F1): the regression test failed first, because the three missing judges weren't added; after the fix add_starters also works with unsaved text and leaves the address on the open judge. Local checks: judges state 35 and browser 4 tests pass, ci.py check exit 0
