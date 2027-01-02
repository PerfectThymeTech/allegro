---
feature: 723-add-mcp-servers
issue: 723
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
converge: converged
converge_passes: 1
converge_gap_passes: 0
updated: 2027-01-02
---

# Gate ledger: 723-add-mcp-servers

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

- 2027-01-02 — scope recorded: no approved design exists yet; compared with issues 723, 719 and 170; changed security rule, interface, data, access and privacy keep the full evidence
- 2027-01-02 — agent decision (visual): no mockup, the issue describes the steps and the list in the existing dialog; the runbook diagram of a tool call changes
- 2027-01-02 — clarify round 1: 4 question(s) posted
- 2027-01-02 — clarify round 1: 4 answered, 0 deferred; the three readings are confirmed and the limits for the plan are recorded
- 2027-01-02 — agent decision Q5: with the setting off, a version whose servers and allowed tools are unchanged can still be published — otherwise every other change would wait, and calls stay refused anyway
- 2027-01-02 — agent decision Q6: a blocked server or tool can't be tried either — the strict reading of the rule that blocks stop every call
- 2027-01-02 — scope reassessed: the answers stay within issue 723 and add no new impact; nothing was approved or built before
- 2027-01-02 — clarify rescan after round 1: no question left; function, data, interface, limits, failures, privacy and terms are clear
- 2027-01-02 — plan written with the new lines for each file, about 900 together, and a section in plain words on how an address is checked; the independent review of that section is running
- 2027-01-02 — independent review of the address protection: sound with required changes, one medium and three low findings; the plan, contracts, data model and tasks now include the corrections, 930 lines instead of 896
- 2027-01-02 — tasks written: 11 tasks in 6 phases, each with its tests and its check; stories 4 and 5 share one phase
- 2027-01-02 — second check of the corrected section by the same review agent: closed; nine more corrections, two medium and seven low, are in the plan and tasks
- 2027-01-02 — before the first analysis: completed the field references of T002, the test for a server's own instructions in T004 and the marks for new parts
- 2027-01-02 — agent decision Q7 (plan): only names with a public IPv4 address, in one spelling, no numeric addresses — closes the hidden forms and keeps blocks reliable
- 2027-01-02 — agent decision Q8 (plan): limits of 4,096 characters and 16 KiB for a tool, and of 512 KiB for an answer, 32 requests and 1 MiB for a call — enough for Microsoft Learn with room to spare
- 2027-01-02 — analyze pass 1: 3 findings, all LOW, no conflict with the constitution and no requirement without a task
- 2027-01-02 — agent decision Q9 (C1, C2, C3, LOW): name the Terraform check with its preparation in T001 and T003, and the limits of a block and the way back to an older release in T008 — each push then has its complete check and document
- 2027-01-02 — analyze passed after 2 passes; waiting for approval
- 2027-01-02 — approval question Q10 posted with the result of the independent review; the answered clarify list stays in the history of this branch
- 2027-01-02 — approved for implementation by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/725#issuecomment-8303137617, with Q5 to Q9 and no mockup; 930 lines are fine and the comparison side by side stays; stop and ask above about 1,050 new lines; T011 checks the last nine corrections in the built code with an agent that did not write it
- 2027-01-02 — scope comparison before T001: issue 723, its comment, the approved design and the full diff are unchanged; only this feature directory differs from main
- 2027-01-02 — T001 done: 72 of 98 new tests and the new Terraform case failed before the change for the named reason; now 194 console tests, 248 Terraform tests and the quick check pass, and the new tests passed 10 times in a row; 58 new lines more than removed
- 2027-01-02 — T002 scope check: same issue, approved design and impacts; nothing new found
- 2027-01-02 — T002 evidence: the new tests failed first because the functions were missing and version 2.7.0 was refused; now 117 backend and 818 management tests of the affected files pass. The code keeps the existing names of the connection list and its catalog where the contract writes other names, and the check of the address spelling lives in the models; behavior as approved
- 2027-01-02 — T003 scope check: same issue, approved design and impacts; nothing new found
- 2027-01-02 — T003 evidence: the new cases failed first because the setting was unknown; now they pass. One named test, that local mode keeps the existing shell, needs a prepared frontend and fails here in the same way without the change; it is left to CI. The fingerprint without the setting is unchanged. No file of an environment was changed
- 2027-01-02 — T003 quick check passed on the finished code; the docs check for the new guide section is still open
- 2027-01-02 — T004 scope check: same issue, approved design and impacts; nothing new found
- 2027-01-02 — T004 evidence: 45 new cases failed first because the request and the list were missing; now all 144 tests of the two named files pass, 10 times in a row. Of the other affected tests 796 pass in the same run, and 10 need a prepared frontend and fail in the same way without the change; they are left to CI
- 2027-01-02 — T004 notes: two small places outside the named files, the list of allowed requests in reflex_security and the wiring in composition. A tool list that breaks the protocol counts as not an MCP server. An error inside an open connection arrives wrapped in a group, so T008 must decide about a changed tool outside of it
- 2027-01-02 — T004 quick check passed on the finished code
- 2027-01-02 — size after T004: 596 new lines of product code, 139 removed, so 457 more than before. The plan still expects about 570 for the rest, which would be about 1,170 new lines or 1,020 more than before. Work stops and asks the maintainer when the new lines pass 1,050
- 2027-01-02 — T003 and T004: the docs check passed. CodeQL was skipped here because its database is too large, so it says nothing about this code; the review in T011 must not rely on it
- 2027-01-02 — paused after T004: session time budget
- 2027-01-02 — resumed: T005
- 2027-01-02 — T005 scope check: same issue, approved design and impacts; main has two new commits without a conflict and without a change of the rules for agents. CodeQL ran in CI for the last pushed commit and passed
- 2027-01-02 — T005: two browser tests were run before the button existed and failed; afterwards all 11 passed in 10 of 10 full runs, the last 7 after the buttons got the look of the dialog. The existing tests of the inspector and of the draft pass (113). The quick check passes. The pictures at 1440 and 320 pixels look right
- 2027-01-02 — T005 also needed two files that its list does not name, for wiring only: the state of the editor and the composition. The plan stays as it is
- 2027-01-02 — Size after T005: 955 new lines and 141 removed in product code. The limit for a question is 1050 new lines
- 2027-01-02 — Ten existing tests for health, entry point, security and settings fail here because the prepared frontend is missing, also without the change of T004. CI has to confirm them
- 2027-01-02 — T009 before T006 to T008: it depends only on T002 and fits below the size limit. Scope check: same issue, approved design and impacts
- 2027-01-02 — T009: before the change 18 of 28 new tests failed, and 10 passed that describe unchanged behavior. Afterwards all 28 pass, by text and by voice, together with the existing tests of the conversation (200). The quick check and the docs check pass
- 2027-01-02 — T009: the model takes at most 1024 characters as the description of a tool, and one tool of Microsoft Learn has 1065. The rest goes into the description of its inputs, so nothing is cut. That the model accepts this is an assumption until it is tried in int with that tool
- 2027-01-02 — T009: the runtime counts each byte of a request as one token, so an environment with such tools needs a high input limit. The document says so. One comment in the judge was corrected too, a file that the task does not name
- 2027-01-02 — Size after T009: 1010 new lines and 147 removed in product code
- 2027-01-02 — Stopped after T009 to ask about the size (Q11): the feature would end at about 1480 new lines, and the approval asks for a question above 1050
- 2027-01-02 — Q11 answered by marvinbuss: option A with at most 1550 new lines. Try it stays. Of two ways in T006 to T010, take the one with fewer states on the page, and one sentence is enough for all problems of a try
- 2027-01-02 — resumed: T006. Scope check: same issue, approved design and impacts; the answer changes no requirement so far
- 2027-01-02 — T006 done: an editor tries a tool before and without saving. 206 unit and contract tests and all 14 browser tests of the servers pass, the late result and keyboard tests pass 10 times each, and the quick check passes. Product code is at 1251 new lines and 148 removed, limit 1550.
- 2027-01-02 — T007 scope check: the issue, the approved design, the answer to Q11 and the diff agree, nothing new. Next is saving a server with its allowed tools.
- 2027-01-02 — resumed: T007. Scope check: the issue, the approved design, the answer to Q11 and the diff agree, nothing new. One named test is missing, then T008
- 2027-01-02 — T007 done: the contract test now also shows that the version published before keeps its server and tools after a later version drops them; all 15 browser tests of the server steps pass, and so does the contract file
- 2027-01-02 — T008 scope check: the issue, the approved design and the change are the same; the gateway compares a tool of a console server with the allowed one before each call
- 2027-01-02 — T008 done: an allowed tool answers through the gateway, and a changed, missing, blocked or unpublished one is refused before the tool is reached. 332 tests of the five files pass. The cases go through the whole gateway and are in the unit file of the servers, so the contract file of the gateway needed no new one. Product code is at 1483 new lines and 173 removed, limit 1550
- 2027-01-02 — T011 in progress: an agent that did not write the code reviewed the built rule. One finding of high, one of medium and one of low severity are corrected with tests, and 324 tests of the four files pass. The result is in research.md. The corrections were not reviewed again
- 2027-01-02 — size: 1548 new lines of product code after these corrections, so T010 does not fit below the limit of 1550
- 2027-01-02 — the quick check passed on the commit with the corrections of the review, with 1712 tests, and so did the docs check
- 2027-01-02 — stopped for Q12: T010 was written outside the branch to count it and brings the product code to 1754 new lines, above the limit of 1550. T011 stays open until the final size is known and Project checks passes
- 2027-01-02 — the same agent checked the corrections: two findings are closed, and it found three more of medium and one of low severity in the third. They are corrected with tests, 338 tests of the four files pass, and the size is 1550 new lines. Nobody has reviewed these last corrections
- 2027-01-02 — the quick check passed again on the commit with the last corrections, with 1712 tests. Waiting for the answer to Q12
- 2027-01-02 — resumed: T010. marvinbuss answered Q12 with A, at most 1850 new lines. Scope check: the issue, the approved design, the answers and the diff agree, nothing new; all runs of Foundation CI on this branch were cancelled on purpose
- 2027-01-02 — T010 done: the dialog lists the servers with their states, the Tools tab says Changed, and an editor compares both versions and allows the tool again. 394 unit, contract and integration tests and the 17 browser tests of the servers pass
- 2027-01-02 — T011 in progress: the same independent agent checked twice more and found ten more points, 8 to 17, among them three of high severity. All are corrected with tests in this commit. The agent has closed 8 to 12 apart from long numbers, which are point 13; it has not seen the corrections of 13 to 17 yet. Product code is at 1837 new lines and 192 removed, limit 1850
- 2027-01-02 — T011 done: the independent agent checked all corrections, the last one in the final product code. No critical or high finding is open, one low finding is documented. Product code has 1850 new lines and 193 removed, limit 1850. The quick check passed with 1712 tests before the last small change; 517 tests of the changed files, ruff and mypy pass after it. Project checks is pending because it runs only when all tasks are ticked
- 2027-01-02 — final-reassessment {"type":"full","changes":"Pass 1 compared the whole diff to the base with every requirement, scenario, success criterion, plan statement, task, principle and test, and found no gap. Spec and plan are unchanged since the approval, and tasks only got ticks. SC-001 and SC-002 need the setting on in int and are checked after the merge, as the plan says. Run on this code: 517 tests of the changed management files, 17 browser tests, 146 tests of the runtime, linter and types. The repository check passed with 1712 tests one small commit earlier, and the documentation check passed. CodeQL gave no result because it skipped the analysis for the size of its database. Eleven older management tests can not pass in this environment and wait for CI. Project checks is pending: every earlier run was stopped while tasks were open","request":{"selection":{"snapshot":{"feature":"723-add-mcp-servers","approval":"commit:3c75419c4033233d1d9855f8c7aba4fee3b58202","head":"commit:0fd18f00ab3c77a3f7acf45183b34739c18d142e","tree":"commit:01657b62654f05a4200cf10b8fb4cf5ceb20e213","base":"commit:1295b41f389558bf33ee2fea91284fdf7471193e","inputs":{"spec":"sha256:e8d026b5f1fcd2dfd3797c6e43091d8888e9471f54491ee16857901389c14764","plan":"sha256:a9ea353d5e435d667ec48eb98086ae67d0d79c1004f465cf2215974d0e767a15","tasks":"sha256:8913f35fffd0ad7884bc703904dc27c367b7938bb1f1c0d72486be0a5d2c4102","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012","FR-013","FR-014","FR-015","FR-016","FR-017","FR-018","FR-019","FR-020","FR-021"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US1/AC5","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US3/AC1","US3/AC2","US3/AC3","US3/AC4","US3/AC5","US4/AC1","US4/AC2","US4/AC3","US4/AC4","US5/AC1","US5/AC2","US5/AC3","US5/AC4"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005","SC-006"],"plan":["plan:public-address","plan:stored-permission","plan:one-gateway","plan:list-and-try","plan:call-comparison","plan:result","plan:runtime","plan:who-and-when","plan:setting-off","plan:limits","plan:dialog","plan:documentation","plan:rollout"],"tasks":["T001","T002","T003","T004","T005","T006","T007","T008","T009","T010","T011"],"constitution":["constitution:I","constitution:II","constitution:III","constitution:IV","constitution:V","constitution:VI","constitution:VII","constitution:VIII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XV","constitution:XVI","constitution:XVII","constitution:XVIII"],"tests":["test:address","test:schema-limits","test:listing","test:try","test:calls","test:changed","test:roles","test:setting","test:configuration","test:runtime","test:browser","test:old-versions"]},"checks":["Project checks","affected tests","repository check","documentation check"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"affected tests":{"outcome":"success"},"repository check":{"outcome":"success"},"documentation check":{"outcome":"success"}}},"approval":"commit:3c75419c4033233d1d9855f8c7aba4fee3b58202","snapshot":"snapshot:a5db8b4733ae5741d29a7fd3ecad50242e10118cfdef19e083b149844c35cb6e","pass":1}
- 2027-01-02 — converged after 1 pass(es); Project checks pending
- 2027-01-02 — the maintainer defers the reviews of the affected owners for security, privacy and operations (constitution X, disabled increment) in https://github.com/PerfectThymeTech/allegro/pull/725#issuecomment-8308131376. Owner of all three is the maintainer. The setting mcp_servers is off by default and in every environment, and without it nothing can be added, listed, tried or called. Planned proof: the tests with the setting missing and off, the Terraform tests of the default and the hash test of versions without such a server. Undo: Recovery in the plan. Activation issue: #297, where the review by an independent agent is recorded. The owner's review is due before anybody else gets access, before real callers and before any other environment
- 2027-01-02 — two more decisions in the same comment: the stricter rules for addresses and answers also count for tools from the list in the program, which is empty in every environment; the limit is 1870 new lines. Corrections of the spec review: inputs that aren't a plain list of names can be entered as JSON, and the focus goes to the result of a try. Product code has 1863 new lines
- 2027-01-02 — second spec review: tools whose inputs can be more than a plain list of names always get the one field for a JSON object, and text that is no JSON object is never sent. Product code has 1869 new lines, limit 1870
