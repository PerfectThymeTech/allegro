---
feature: 347-test-lab-revision-choice
issue: 347
awaiting: agent
clarify: passed
clarify_rounds: 1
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

# Gate ledger: 347-test-lab-revision-choice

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

- 2026-12-27 — agent decision (visual): the issue's header image without the buttons of 158 and 160, Revision like Voice, list with own draft, live, then earlier — it is the image the issue supplies and matches 142
- 2026-12-27 — clarify round 1: 4 question(s) posted as P347-1
- 2026-12-27 — scope compared on resume: issue 347 text unchanged; the four answers settle open points and add none. No product code exists. main has nothing new to merge
- 2026-12-27 — clarify round 1: 4 answered, 0 deferred. P347-1 Q1-Q4: A, decided by Copilot under @marvinbuss's standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from his account (https://github.com/PerfectThymeTech/allegro/pull/419#issuecomment-8109674654); not a personal decision by him
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan done: permit names id and fingerprint, server-made copies, one new runtime read endpoint; reviews proposed for deferral to #299 and #298
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 1 of 44ab79d: 6 findings (F1 HIGH, F2 and F3 MEDIUM, F4 to F6 LOW); F1 goes to a person after the next pass; tasks reopened for the plan corrections
- 2026-12-27 — agent decision Q5 (F2, MEDIUM): T001 and T002 also add the new route to the fixed trace and metric lists, the exact OpenAPI path test and code/contracts/README.md — without them the new route shows as unmatched and the path test fails
- 2026-12-27 — agent decision Q6 (F3, MEDIUM): a draft session checks the editor role itself while it runs — today's check skips that role when testers can test alone, and the spec requires the session to end
- 2026-12-27 — agent decision Q7 (F4, LOW): a conflicting request and an application token that names a choice also get a denied record; malformed or not signed-in requests stay without one — keeps one record per request that names a valid choice
- 2026-12-27 — agent decision Q8 (F5, LOW): T004 adds the page's note on which tools a test can use — the plan promised it but no task built it
- 2026-12-27 — agent decision Q9 (F6, LOW): the plan's file list names mgmt/page_registry.py — T004 already changes it
- 2026-12-27 — tasks redone for Q5 to Q9; also completed two references found on the way: T005 cites each field of the frozen copy, and T004 names FR-010's clear message
- 2026-12-27 — analyze pass 2 of 180cc84: Q5 to Q9 hold, 1 finding(s) posted as questions (F1 HIGH as Q10, P347-2)
- 2026-12-27 — scope compared on resume: issue 347 text unchanged since round 1; the Q10 answer narrows FR-006 and SC-001 and adds one sentence on the page, no new impact. No product code exists. main has nothing new to merge
- 2026-12-27 — analyze round 2: Q10 answered A (F1 HIGH), decided by Copilot under @marvinbuss's standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from his account (https://github.com/PerfectThymeTech/allegro/pull/419#issuecomment-8109946488); not a personal decision by him. The question as asked: https://github.com/PerfectThymeTech/allegro/blob/8e52e706ca45cda213cad05d17bbc3f2151a3ec5/specs/347-test-lab-revision-choice/questions.md
- 2026-12-27 — spec changes for Q10 (FR-006, SC-001, one new scenario): clarify, plan, tasks, analyze and approval reopened
- 2026-12-27 — agent decision Q11 (clarify, FR-016): only editors see the name of a tool that can't run in the test; other testers read the sentence without the name — Q1 gives them number and date only, and #141 FR-009 keeps tool names from them
- 2026-12-27 — Q11 withdrawn before any use: it contradicted the Q10 answer ('It names that tool'), so the agent may not settle it. The spec follows the answer: the sentence names the tool to every tester. #141 FR-009 keeps tool names in the trace from testers without the editor role; the approval question names this difference for a person to decide
- 2026-12-27 — clarify passed again after 1 round; a fresh scan of the spec with the Q10 answer found no remaining questions
- 2026-12-27 — plan and tasks updated for Q10: T004 and T006 show one sentence that names the tools live doesn't allow, only when there are some; this replaces the page note of agent decision Q8. The server's tool rule stays unchanged
- 2026-12-27 — analyze pass 3 of 4d92883: F1 is resolved by Q10; 1 finding, F7 (LOW): the plan's sample sentence on tools doesn't say what FR-016 requires
- 2026-12-27 — agent decision Q12 (F7, LOW): the sentence reads '*Tool* can't run in this test for agents that may not use it live.' — it says that the tool can't run, as FR-016 requires, and stays right when live allows the tool for another agent
- 2026-12-27 — tasks rechecked after the plan's wording fix: T004 and T006 point to the sentence in the plan, so they need no change
- 2026-12-27 — analyze pass 4 of commit e7e55ae1dc449177a4db9d5034805ad7850b8040: no findings; F7 is resolved
- 2026-12-27 — analyze passed after 4 pass(es); waiting for approval
- 2026-12-27 — approval asked as the single question Q13 (round 5): the design at e7e55ae1, the agent decisions, the review deferral to 299 and 298, and the tool name for testers without the editor role
- 2026-12-27 — Q13 answered A: spec, plan and tasks at e7e55ae1 approved for implementation, with agent decisions Q5 to Q7, Q9 and Q12. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from the account of marvinbuss, as principle XI allows; not a personal decision of his (https://github.com/PerfectThymeTech/allegro/pull/419#issuecomment-8110284455)
- 2026-12-27 — deferred with this approval, decided the same way: security, privacy and management page owner reviews of the Test Lab to 299; security and privacy reviews of drafts to 298. marvinbuss owns both and adds the entries. Rationale: the code is switched off everywhere and can be reverted. Planned proof: no checked-in environment selects v2, live wires no draft store. Due before v2 is switched on (297) or drafts are. Merging and switching on are not covered
- 2026-12-27 — the tool sentence may name the tool to testers too; the review in 299 looks at it again (https://github.com/PerfectThymeTech/allegro/pull/419#issuecomment-8110284455)
- 2026-12-27 — scope compared before T001: issue 347 and design unchanged since e7e55ae1, main merged. Checks per task are ci.py quick, changed test files and the browser tests of the page; the complete run is left to CI, as the approval says
- 2026-12-27 — T001 done: new tests seen red first, then green for text and voice; neighbouring suites pass (named revision, permit vector, configuration cache, admission, text and voice endpoint, conversation, observability). adapters/identity.py needed no change because the model already validates the claim. The complete ci.py test was left to CI, as the approval says
- 2026-12-27 — scope compared before T002: issue 347 and design unchanged since e7e55ae1, no new impact
- 2026-12-27 — T002 done: new tests seen red first, then green (runtime configuration, metrics, management composition: 103 passed). An id that is not a published revision is refused before the store is read, because the same container holds the live pointer and the permission authority
- 2026-12-27 — scope compared before T003: the issue, the approved design and the diff of T001 and T002 match, nothing was added or dropped. The text stream of the runtime names no revision, so for text the runtime's own fingerprint check protects the session; for voice the console compares the ready message, which adapters/test_session_client.py checks
- 2026-12-27 — T003 done: new tests seen red first, then green. Six test files (tickets, permit vector, backend connection, test console, restore of a draft unchanged, composition) pass with 369 tests; the 95 browser tests of both test pages pass; ruff and mypy are clean. ci.py quick passes: its backend part ran on T001 and T002, its management part on the finished code of T003. The complete ci.py test was left to CI, as the approval says
- 2026-12-27 — T003 notes: adapters/backend_connection.py needed no change, because later turns copy the signed permit with its revision. The comparison with the ready message of a voice session sits in adapters/test_session_client.py. A draft choice of an editor is refused with an error record until T005 adds the store
- 2026-12-27 — main merged without conflicts (410, latency of turns). Affected tests rerun on the merge: 442 backend, 222 management and 26 browser tests of the formatting in both test pages pass; CodeQL reports no alerts
- 2026-12-27 — blocked after T003: T004 needs pull request 409, which is not on main yet, so this session stops as the approval says. Waiting on a person to continue once 409 has merged; no question is open
- 2026-12-27 — resumed: T004, after 409 reached main (https://github.com/PerfectThymeTech/allegro/pull/419#issuecomment-8111965096). Scope compared: issue 347 and the approved design are unchanged since e7e55ae1, main merged without conflicts, nothing was added or dropped
- 2026-12-27 — T004 done: the browser tests of both test pages, the formatting tests that drive the page scripts on a page of their own, and the unit tests of the page state pass together with 367 tests; the changed backend file passes with 57; the management part of ci.py quick, ruff and mypy pass. The backend part of ci.py quick was not run, because only one backend test file changed
- 2026-12-27 — T004 notes: Show more is an entry of the list; testers get number and date only, titles and reasons of a refusal go to editors; the sentence about tools goes to every tester; state/test_console.py needed no change. Drafts are not offered on the page before T006
- 2026-12-27 — scope compared before T005: issue 347, the approved design and the diff of T001 to T004 match, nothing was added or dropped
- 2026-12-27 — T005 done: 279 tests pass (the new tests of the copies, tickets, permission order, capability gateway, both compositions, and the draft tests unchanged); the browser tests of both test pages, the formatting tests and the unit tests of the page state pass; the management part of ci.py quick, ruff and mypy pass. Each protection was removed once on purpose, and a test failed every time. The backend part of ci.py quick was not run, because no backend file changed. The complete ci.py test was left to CI, as the approval says
- 2026-12-27 — T005 notes: api/runtime_test_revision.py needed no change, because the service behind it now reads copies too. The live composition wires no copies, so a draft choice is refused there. If the server stops between the write of a copy and the start, the copy can't be read after 15 minutes and storage removes it
- 2026-12-27 — scope compared for T006: issue 347, the approved design and the diff of T001 to T006 match, nothing was added or dropped
- 2026-12-27 — T006 done: the browser tests of both test pages, the formatting tests, the draft page tests and the unit tests of the page state pass, with a new journey that starts a test on the own draft, changes it and sees the notice; 279 tests of the copies, tickets, drafts, permission order, gateway and both compositions pass; the management part of ci.py quick, ruff and mypy pass. Four new protections were removed once on purpose; one was missed at first, so a check was added, and now a test fails for each. The structure test of the page frame counts one more child, the check every 15 seconds that exists only while a draft test runs. The backend part of ci.py quick was not run, because no backend file changed. The complete ci.py test was left to CI, as the approval says
- 2026-12-27 — T006 notes: only an editor on a host with copies sees the draft, so nobody does until 298. Changed since compares the stored source of the copy with the draft. The live composition wires no copies; 298 must pass them to the runtime endpoint, to the reader of tool calls and to the page together
- 2026-12-27 — scope compared for T007: issue 347, the approved design and the diff of T001 to T007 match, nothing was added or dropped
- 2026-12-27 — T007 done: four tests connect the tickets, copies and endpoints of management with the permit check, configuration client and reservation of the runtime; only the store and the identity of the runtime are stand-ins. They cover a draft test beside a live test, a permit used twice, two editors with drafts, a colleague's permit, an editor role removed during a test, a changed copy, and an older runtime that refuses the permit. They found no fault in T001 to T006. Three checks of the runtime were removed once on purpose, and a test failed every time. The management part of ci.py quick and ruff pass. No product code changed, so the browser tests were not rerun after T006. The complete ci.py test was left to CI, as the approval says
- 2026-12-27 — Correction: commit a6553c6 has the title of T006 but holds only a first, failing version of the T007 test, which was pushed by mistake. The commit of T007 replaces it
- 2026-12-27 — main merged without conflicts (163, Studio prompts). On the merge 265 management tests, mypy, the browser tests of the Test Lab page and the formatting tests pass; CodeQL reports no alerts. The test page of the first console and ci.py quick were not rerun after the merge
- 2026-12-27 — paused after T007: session time budget
- 2026-12-27 — resumed: T008. Scope compared again: issue 347, the approved design in the pull request history and the diff of T001 to T007 match; main has nothing new; T008 adds one browser journey and evidence only
- 2026-12-27 — T008 found a real defect: when the restart question closed after the new text session was already live, the focus moved from the message field to the Revision button. The return of the focus now leaves the message field alone if it has the focus; the voice choice of 142 shares this code and is fixed too. The same journey under processor load failed 3 of 8 times before and 0 of 8 after. The live entry of the list also got vertical space, because its two lines sat tight against the border at 320 px
- 2026-12-27 — T008 done: the keyboard journey passes in dark and light. On the final code both browser test pages, the formatting tests and the unit tests of the test page pass (254). After the list change and before the focus fix, 274 management tests of tickets, permit, copies, revision boundary, endpoint, composition and state and 239 runtime tests of permit, text endpoint and named revision pass. ci.py quick for both services passed before these two page changes and was not repeated after them. The complete ci.py test was left to CI, as the approval says
- 2026-12-27 — T008 look: compared with the image in 347 in both themes at 1440 and 320 px. Revision and Voice have the same height, background, border, radius and font, and nothing scrolls sideways. Screenshots: dark 1440 https://github.com/user-attachments/assets/808eae31-6cf3-4503-9554-e5301b19bd35 , light 1440 https://github.com/user-attachments/assets/fe89dc32-c4ef-4a27-babf-6b1edaa3c2a5 , dark 320 https://github.com/user-attachments/assets/ef7a0562-9f9c-4e9c-a931-4acb078fb752
- 2026-12-27 — T008 off: the default page frame is still the first console; no environment, workflow or image selects v2 or a draft store, and this branch changes nothing in infrastructure, workflows or images. Only a composition that tests call builds the store of copies, the list of revisions exists only with v2, and the test page of the first console never sends a choice
- 2026-12-27 — scope compared for the end of implementation: issue 347, the approved design and the final diff match; the only change outside the revision choice is the focus fix in the restart question that it shares with the voice choice
- 2026-12-27 — implementation complete: T001 to T008, commit c586d05
- 2026-12-27 — ci.py check passes on 9af58c1, the final code: exit 0, 1939 tools tests passed and 9 skipped. The only code change after the 254 browser and unit tests of the page is one word in a docstring. CodeQL stopped with a timeout, so it has no result for this session. The Foundation CI run of c586d05 was cancelled, as announced for drafts
- 2026-12-27 — converge pass 1 prepared, not counted: runtime, tickets, copies, endpoint, page state, components and docs were read against FR-001 to FR-016, SC-001 to SC-006, all scenarios and N1 to N8, and no gap was found. Missing are fresh checks on one commit. The next session repeats the comparison and runs ci.py quick, the changed test files, the browser tests of both test pages with the formatting tests, and ci.py check. The complete ci.py test stays with CI, as PR comment 8111965096 says
- 2026-12-27 — paused in converge after pass 0: session time budget
