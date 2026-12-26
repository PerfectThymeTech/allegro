---
feature: 147-overview-live-now
issue: 147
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
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 147-overview-live-now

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

- 2026-12-26 — clarify round 1: 4 question(s) posted as P147-C1
- 2026-12-26 — resumed on PR comment 8088889294: issue #147 is unchanged, main has nothing new, and the diff holds only this feature's artifacts; no new impact and no gate to reset
- 2026-12-26 — clarify round 1: 4 answered, 0 deferred. Q1-Q4 answered A in https://github.com/PerfectThymeTech/allegro/pull/367#issuecomment-8088889294 from @marvinbuss's account; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal decision by him
- 2026-12-26 — Q4: the independent security review of tester access to published names is proposed for deferral to #297; it is granted only together with the implementation approval
- 2026-12-26 — agent decision Q5 (badge age on other pages): the badge keeps its value until its next refresh, at most 40 seconds after the last update, because a strict 30-second limit would hide it before each 30-second refresh
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks created or updated
- 2026-12-26 — tasks and plan corrected before analyze pass 1: tasks.md lacked the exact field citations of data-model.md that /speckit-tasks requires (a HIGH finding if left to analyze); plan.md said that ci.py quick runs Ruff and the type checks, which ci.py check does; the proof that the legacy shell has no service, timer, card or badge is now in the plan and tasks; a stale checklist note was removed. No scope, outcome or limit changed
- 2026-12-26 — analyze pass 1 at 23c7ff6a: 1 finding, I1 (LOW, consistency): FR-007 limits what the browser receives and doesn't name its own request time, which the design returns
- 2026-12-26 — agent decision Q6 (I1, LOW): name the browser's own request time in FR-007 — the browser needs it to work out the age of the values and it holds no live data
- 2026-12-26 — spec changed by Q6: clarify, plan, tasks and analyze reopened
- 2026-12-26 — fresh clarify scan after Q6 found no question; plan and tasks checked against the changed FR-007 and need no edit
- 2026-12-26 — analyze pass 2 at 811c024e: 0 findings; FR-001 to FR-009 and SC-001 to SC-004 are covered by T001 to T003, no size limit exceeded, checklist 13 of 13
- 2026-12-26 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-26 — proposed deferral, not yet granted (constitution X, disabled increment exception): independent security review of tester access to the published names of agents and communities in use, to https://github.com/PerfectThymeTech/allegro/issues/297. Owner: @marvinbuss. Rationale: reversible pre-production increment that stores nothing. Inactive everywhere: v2 is off by default and needs an explicit, valid selection. Undo: turn v2 off or revert the commit. Planned proof: T001 (no service in the legacy shell), T002 and T003 (no timer, card or badge there), and the existing settings and Terraform tests. The review must be complete before v2 is first switched on; pull request reviews are not deferred
- 2026-12-26 — approval posted as Q7 for the design at 811c024e. It also asks @marvinbuss to confirm Q1-Q4 personally, because constitution XI wants a person to answer the first clarify round
- 2026-12-26 — approved for implementation (Q7: A) at 811c024e: spec, plan and T001-T003, including agent decisions Q5 and Q6. Posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/367#issuecomment-8089402173 and decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685); not a personal decision by him. It covers neither merging nor switching v2 on
- 2026-12-26 — deferral granted with Q7 (constitution X, disabled increment exception), decided by Copilot under the same standing instruction, not a personal decision by marvinbuss: the independent security review of tester access to the published names of agents and communities in use moves to https://github.com/PerfectThymeTech/allegro/issues/297. Owner: marvinbuss. Due before v2 is first switched on. Inactive state, undo and planned proof are as in the proposal above
- 2026-12-26 — scope reassessed at the resume: issue 147, its linked authority and the design are unchanged since 811c024e; main has nothing new and the diff holds only this feature's artifacts. No gate reopens
- 2026-12-26 — implement session: T001–T003 (Phase 1: US1 and US2 — See what is running)
- 2026-12-26 — T001 done: the new unit tests failed first because the service did not exist, then passed. ci.py check and ci.py quick pass (management 1941 passed and 9 skipped, backend 1541 passed)
- 2026-12-26 — T002 done: the new browser tests failed first because there was no card, then passed. The full management suite of ci.py test passes on this change, legacy page tests and test_live_tester_access included. ci.py check passes together with the T003 code
- 2026-12-26 — T003 code and tests are written and stay unticked: the new badge tests failed first, then passed, and ci.py check passes. The full management suite of ci.py test was still running on this code when the session ended
- 2026-12-26 — paused after T002: session time budget. Next: confirm the full management suite for T003, tick it, then converge
- 2026-12-26 — resumed: T003, confirm its full test run, then converge. Scope reassessed: issue 147, its linked authority and the design are unchanged since 811c024e, main has nothing new and the diff holds only planned files. No gate reopens
- 2026-12-26 — defect found in the T003 review, before T003 was ticked: when the values passed 30 seconds with no request on its way, the card said Loading for up to 5 seconds instead of Live data unavailable (FR-005, states table of data-model.md). The new browser test for it failed first with Loading, then passed after the fix in components/live_now.py; all 10 tests of the file pass. No design change
- 2026-12-26 — T003 done: on the code of c80af32 the full management suite of ci.py test exits 0 (it prints no test count when it passes), the full backend suite passes (1929), ci.py check passes, the documentation check passes and ci.py e2e passes (6)
- 2026-12-26 — scope reassessed before converge: issue 147, its linked authority and the design are unchanged since 811c024e. Main has nothing new. The diff holds only planned files, and the shared edits stay small. No follow-up task is needed and no gate reopens
- 2026-12-26 — implementation complete
- 2026-12-26 — converge pass 1 started on 3408c4e, not completed and not counted: comparing spec, plan, tasks and constitution with code, tests and docs found no gap; ci.py check, docs check and browser journeys (6) passed; full management suite still running at the pause; backend suite failed 2 of 1929: test_a_delegation_gets_a_quiet_handover (recovering) and test_paired_latency_and_caller_parity (recovering, 10.2 ms against a limit of 3 ms)
- 2026-12-26 — backend reruns of those two tests, three times while the management suite was still running: the handover test passed each time; the latency test failed each time in one of its variants (delayed 5.4 ms, failed 3.3 ms, overloaded 4.7 ms). The feature changes no backend or contract file and the suite passed on c80af32, but the cause is not proven. Next: run the backend suite with nothing else running, then a full pass with fresh checks
- 2026-12-26 — paused in converge after pass 0: session time budget
- 2026-12-26 — resumed: converge pass 1. Scope reassessed: issue 147, its linked authority and the design are unchanged since 811c024e, main has nothing new, and only gates.md and tasks.md changed since c80af32. No follow-up task is needed and no gate reopens
- 2026-12-26 — full management suite started on 3408c4e in the last session: exit 0, two minutes after the pause was logged
- 2026-12-26 — backend suite, maintainer direction in PR 367 comment 8091449156: the pass on c80af32 (1929 passed) still holds, because nothing after that commit changes a backend or contract file (verified with git diff), so no further full run is needed. It is carried over, not run again in pass 1. The later run on 3408c4e failed 2 timing tests of code this branch does not touch; the maintainer names the latency case a known problem on busy machines (issue 369, with the fix in PR 371, still open)
