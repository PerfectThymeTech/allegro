---
feature: 150-studio-inspector-tabs
issue: 150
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
converge_passes: 1
converge_gap_passes: 1
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 150-studio-inspector-tabs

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

- 2026-12-26 — clarify round 1: 3 question(s) posted (P150-C1)
- 2026-12-26 — clarify round 1: 3 answered, 0 deferred; P150-C1 Q1 A, Q2 A, Q3 A in PR 354 comment 8085370562, posted by the maintainer's Copilot project under his standing instruction (issue 176 comment 8077649685)
- 2026-12-26 — agent decision Q4 (changed label): the item's own settings only, compared with the loaded revision or marked by the saved draft — matches History and needs no API change
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks created or updated
- 2026-12-26 — analyze pass 1 at edeb29d: 4 findings (3 MEDIUM, 1 LOW), all settled as agent decisions
- 2026-12-26 — agent decision Q5 (F1, MEDIUM): keep today's Enabled switch in T001 and today's community form until T005 — no push may drop a control
- 2026-12-26 — agent decision Q6 (F2, MEDIUM): read revisions without change records fifty at a time — one query each could reach the time limit on every Retry
- 2026-12-26 — agent decision Q7 (F3, MEDIUM): name the main threat and the planned proof of the disabled increment exception — constitution X asks for both
- 2026-12-26 — agent decision Q8 (F4, LOW): state that the last published line is for agents, add the unit test command and test closing after deletion — wording and coverage only
- 2026-12-26 — plan and tasks updated after analyze pass 1
- 2026-12-26 — analyze pass 2 at cb22bc7: no findings
- 2026-12-26 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-26 — approval question Q9 posted for the design at cb22bc7
- 2026-12-26 — approved for implementation by @marvinbuss: Q9 A for the design at cb22bc7, decided personally (https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8088025541); merging and switching v2 on are not covered. He also confirmed P150-C1 Q1 A, Q2 A and Q3 A as his own
- 2026-12-26 — agent decisions Q4 to Q8 stay decided by Copilot: @marvinbuss approved the design that contains them, but they were not listed for him one by one (https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8088025541)
- 2026-12-26 — disabled increment exception (constitution X), granted by @marvinbuss (https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8088025541). Rationale: a reversible, read-only pre-production increment that exists only in the v2 shell, which no environment selects. Deferred: the independent privacy and security review of the history endpoint, until before v2 is first switched on. Owner: @marvinbuss. Activation issue: #297. Planned proof: no checked-in environment selects v2; missing or invalid settings, upgrades and rollback keep the legacy shell; the legacy shell has no history endpoint (T003). Undo: leave v2 unselected or revert
- 2026-12-26 — scope reassessed: issue #150, the approved design at cb22bc7, the merge of main (#320, #182) and the diff (feature artifacts only) match; T001 is in scope; #351 is still open; scope unchanged
- 2026-12-26 — implement session: T001–T001 (Phase 1: US2 — reach settings through tabs)
- 2026-12-26 — T001 evidence: the new inspector tests failed before the code (first failure: no "Alpha entry" heading) and pass with it; 207 passed for the inspector, Studio, legacy editor, controls and drafts; ci.py check and ci.py quick exit 0. ci.py check first failed on one type error in instructions.py, now fixed. Screenshots checked in both themes, the drawer and a low window
- 2026-12-26 — scope reassessed after T001: the diff matches T001 of the approved design at cb22bc7 (new inspector modules, an optional tabs() argument, reusable parts of today's agent form, the inspector call in studio.py); no new rule, storage or endpoint; #351 not merged; scope unchanged
- 2026-12-26 — paused after T001: Phase 1 done
- 2026-12-26 — resumed: T002 (requested in https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8088914082)
- 2026-12-26 — scope reassessed: issue #150, the approved design at cb22bc7 and the diff through T001 match; main is merged and unchanged; #351 is still open; scope unchanged
- 2026-12-26 — implement session: T002–T002 (Phase 2: US1 — see an agent's status and switch it)
- 2026-12-26 — T002 evidence: the 11 new unit tests failed before the code and pass with it; inspector, Studio, legacy editor, drafts and channels browser tests pass; ci.py check and ci.py quick exit 0. ci.py quick first failed because the inspector loaded personal draft state in shipped builds; fixed by loading it only on a personal-draft host, contract test unchanged. Screenshots checked in both themes and at 390 px; a saved draft keeps the changed label after signing in again
- 2026-12-26 — scope reassessed after T002: the diff matches T002 of the approved design at cb22bc7, plus one small shared edit it did not name: an optional described_by argument of switch(), needed for the plan's 'A disabled switch has its reason as its description'. The editor also remembers whether personal drafts are on. An agent in a disabled community says 'Community disabled', because callers can't reach it. No new rule, storage or endpoint; scope unchanged
- 2026-12-26 — paused after T002: Phase 2 done
- 2026-12-26 — resumed: T003 (automatic continuation 1 of up to 8)
- 2026-12-26 — scope reassessed: issue #150, the approved design at cb22bc7 and the diff through T002 match; main has nothing new; scope unchanged
- 2026-12-26 — implement session: T003–T004 (Phase 3: US3 — see when an agent changed)
- 2026-12-26 — T003 done: the contract tests failed first (12 for the missing module, plus the missing v2 route), then the contract, Releases and composition tests pass (58), and ci.py quick passes (exit 0)
- 2026-12-26 — T004 done: the new browser tests failed first (no last published line), then the inspector, Studio and Releases browser tests pass (26) and ci.py check exits 0. ci.py quick first failed on a typing error and an empty child in the shared empty state; after the fixes its management step passes, and its backend step had passed with no backend change since. The existing keyboard test test_editing_with_the_keyboard_only[chromium-light-1440] failed once (focus not back on the canvas card), then passed in 10 reruns, 6 of them under load; it also passed 6 times without T004. Cause unknown
- 2026-12-26 — scope reassessed after T004: the diff matches T004 of the approved design at cb22bc7, plus one small shared edit it did not name: empty_state() leaves out a missing action instead of rendering an empty child. No new rule or storage; scope unchanged
- 2026-12-26 — paused after T004: Phase 3 done
- 2026-12-26 — resumed: T005 (automatic continuation 2 of up to 8)
- 2026-12-26 — scope reassessed: issue #150, the approved design at cb22bc7 and the diff through T004 match; main has nothing new; #351 is still open, so the Add an agent form stays in Settings; scope unchanged
- 2026-12-26 — implement session: T005–T005 (Phase 4: US4 — edit a community in the same layout)
- 2026-12-26 — T005 done: the new community tests failed first (no community header text, labels or tabs), then the two inspector test files, the frame component, Studio and legacy editor tests pass (145), and ci.py check and ci.py quick exit 0. Both themes and the narrow drawer looked right in screenshots. Today's rules refuse a community switch only for default communities, which have no switch, so the refused switch is a unit test of the event. #351 is still open, so Add an agent stays in Settings
- 2026-12-26 — scope reassessed after T005: the diff matches T005 of the approved design at cb22bc7. Today's community form is split into functions that both pages use, with the legacy page's output unchanged. No new rule, storage or endpoint; scope unchanged
- 2026-12-26 — paused after T005: Phase 4 done
- 2026-12-26 — resumed: T006 (automatic continuation 3 of up to 8)
- 2026-12-26 — scope reassessed: issue #150, the approved design at cb22bc7 and the diff through T005 match; main has nothing new; #351 is still open, so the Add an agent form stays in Settings; scope unchanged
- 2026-12-26 — implement session: T006–T007 (Phase 5: Journey and documentation)
- 2026-12-26 — T006 evidence: the new keyboard-only journey passes in light and dark at 1440 and 360 px (switch, prompt edit, all four tabs, Show older, community tabs) with the axe and contrast checks. It found nothing to fix in studio_inspector/. Inspector and Studio browser tests pass (27); screenshots compared with the issue's images in both themes. The pinned Chromium was missing in this session and was installed with playwright install chromium
- 2026-12-26 — scope reassessed before T006 push: test only, matches the approved task; issue, design and obligations unchanged
- 2026-12-26 — T007 evidence: both guides describe the inspector as v2 only; statements checked against the modules, state and endpoint; ci.py check passes including the documentation check
- 2026-12-26 — scope reassessed before T007 push: text of the two approved guides only, no new diagram (Q2); issue, design and obligations unchanged
- 2026-12-26 — scope reassessed against the full diff: issue #150, the approved design at cb22bc7 and the code match; three small shared edits beyond the two named ones are recorded above (switch description, empty state, split community form); no new rule, storage, setting or dependency; scope unchanged
- 2026-12-26 — implementation complete
- 2026-12-26 — converge pass 1 (full, initial): 1 gap, next=repair. Snapshot head 04c285887d30357ef1beae04d3eb47b4e4b36d1b, tree 89b56e640c22b5243ef99e1a439f9584d189f7c0, base 38435e83329e7414ebc692e013a38cdf819138b7, approval be9bfc4aed28c7a93cfc04cb163bc39eeaafc3e9; all 64 keys checked (FR-001 to FR-010, 15 acceptance scenarios, SC-001 to SC-004, 7 plan decisions, T001 to T007, 12 principles, 9 test files). Gap F1 (HIGH, partial, test:shell-browser): T005 replaced the community form in v2, but two existing v2 browser tests still look for its group 'Community alpha'; appended as T008. No gap found in the application code
- 2026-12-26 — converge pass 1 checks on that snapshot: ci.py check, ci.py frontend, the documentation check and ci.py e2e exit 0; CodeQL 0 alerts. Failed: the five browser files that open the v2 Studio, 73 passed and 2 failed (test_shell.py::test_editors_still_publish_separately[chromium-v2], test_frame.py::test_candidate_reauthentication_preserves_same_user_draft), and the CI job Linux image health and browser smoke (run 51939953453 attempt 1, job 160588314095) on the first of them. Not finished for lack of time: ci.py test; the backend part was stopped at 26 percent and the management part at 89 percent, both without a failure until then
- 2026-12-26 — scope reassessed with T008: it changes only existing tests to match the approved layout of T005; issue #150, the approved design at cb22bc7 and all obligations unchanged; #351 is still open; scope unchanged
- 2026-12-26 — paused in converge after pass 1: T008 waits for a fresh session, because this one already implemented T006 and T007
- 2026-12-26 — resumed: T008 (requested in https://github.com/PerfectThymeTech/allegro/pull/354#issuecomment-8092187203)
- 2026-12-26 — scope reassessment before T008: issue #150, the approved design (cb22bc7) and the diff against main are unchanged in scope; T008 changes only the lookup in two existing browser tests, or the application if a test then finds a real defect
- 2026-12-26 — implement session: T008–T008 (Phase 6: Convergence)
- 2026-12-26 — T008 done: with v2, both journeys now find the community's Name field in the tab Settings; the legacy variant keeps its lookup and no assertion changed. Both tests pass (3 variants). Their first attempt failed before reaching the app because downloading Bun returned HTTP 503. No problem in the app showed up after the lookup. The full management suite then passed once, alone, on code/management tree 705f2aa1523f955a2c61ac277299ce2ab18c8e94 (16 min). ci.py check, frontend and e2e pass. The backend part of ci.py test was not run in this session: @marvinbuss said it is not needed because this branch changes no backend file (comment 8092187203)
- 2026-12-26 — scope reassessment (implementation end): compared issue #150, comments 8085370562, 8088025541 and 8092187203, the approved design at cb22bc7 and the whole diff including T008 and the merge of main (#371: one backend load test and docs/capacity.md); scope and obligations are unchanged. #351 is still open, so the community's Add an agent form stays in Settings
- 2026-12-26 — implementation complete
