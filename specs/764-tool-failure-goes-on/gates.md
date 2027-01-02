---
feature: 764-tool-failure-goes-on
issue: 764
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
converge: converged
converge_passes: 2
converge_gap_passes: 1
updated: 2027-01-02
---

# Gate ledger: 764-tool-failure-goes-on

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

- 2027-01-02 — specified from issue 764. Its start condition is met, because issue 723 is merged. Issue 170, the tools that change something, is still open
- 2027-01-02 — clarify round 1: 3 questions posted as P764C1, about the time kept free for the answer, the kinds of failure that are covered, and reading after an unclear change
- 2027-01-02 — scope compared on resume: issue 764 is unchanged, the branch holds only this specification. The answers widen the covered failures to refused calls and unusable inputs and raise the size limit to 250 lines. No impact changes, the track stays standard
- 2027-01-02 — clarify round 1: 3 answered, 0 deferred. All recommendations accepted in https://github.com/PerfectThymeTech/allegro/pull/776#issuecomment-8312193895
- 2027-01-02 — agent decision Q4 (FR-004): only failed calls count towards the limit of two equal calls in one answer — the issue limits how often a failure is repeated, and a call that worked already has its result
- 2027-01-02 — clarify passed after 1 round; fresh scan found no remaining questions
- 2027-01-02 — plan done: every failed call is told to the agent, failed reads are closed beside the answer, 133 of 250 product lines counted in a trial outside the repository, and a three-way merge with pull request 757 has no conflict
- 2027-01-02 — tasks done: a regression with the real client, the fix with its tests, and the documents
- 2027-01-02 — analyze pass 1: 4 findings. F1 MEDIUM, an interruption during a call leaves the attempt of a reading tool open. F2 MEDIUM, the first two tasks don't name the restored chapter and a phase names no story. F3 LOW, the plan misses a known limit and three places in the documents. F4 LOW, the changed voice tests have no check before the push
- 2027-01-02 — agent decision Q5 (F1, MEDIUM): an interrupted call of a tool that only reads is closed like a failed one — the spec already asks that it works again in the next answer, and a trial showed that it was refused without this
- 2027-01-02 — agent decision Q6 (F2, MEDIUM and F4, LOW): the tasks name the restored chapter and the stories, and run the two changed voice tests by name — this changes no scope and shows a fault before the push
- 2027-01-02 — agent decision Q7 (F3, LOW): a call of a tool that the agent was not offered still ends the turn, as documented today, and the plan says so — no tool runs there, and features 582 and 660 set that rule
- 2027-01-02 — analyze pass 2 on commit 77ec6af4: no findings. Every requirement has a task and a check, 3 tasks, no size limit exceeded, 136 of 250 product lines in the trial
- 2027-01-02 — analyze passed after 2 passes; waiting for approval
- 2027-01-02 — approved for implementation by @marvinbuss
- 2027-01-02 — approval source: https://github.com/PerfectThymeTech/allegro/pull/776#issuecomment-8312800940, answer A to Q8 for the design at 77ec6af4; agent decisions Q4 to Q7 confirmed, the limit stays at 250 new lines, and one push for each group of tasks
- 2027-01-02 — scope compared before the implementation: issue 764 is unchanged, spec, plan and tasks are as approved, the branch holds only this feature directory. Same impacts, standard track
- 2027-01-02 — reproduction {"requirement":"docs/conversation-endpoints.md#tools-of-servers-from-the-console","test":"code/backend/tests/unit/test_tool_failure.py::test_a_failed_tool_never_ends_the_conversation","revision":"snapshot:be1a4c3bdb58d0285b2a3421acaad9eb82258a70df09f1c0482c789857eb735c","expected":"A tool call that fails or takes too long never ends the conversation. The agent is told that there is no result, answers in time and goes on. A tool that only reads can be called again in the same conversation.","actual":"In all six cases, by text and by voice, the turn ended with the error work_unavailable and no answer came.","result":"fail"}
- 2027-01-02 — regression {"requirement":"docs/conversation-endpoints.md#tools-of-servers-from-the-console","test":"code/backend/tests/unit/test_tool_failure.py::test_a_failed_tool_never_ends_the_conversation","revision":"snapshot:42ff91d901d5c049fdf57db58d4861e74138576031ae40719638898f9c2255f1","expected":"A tool call that fails or takes too long never ends the conversation. The agent is told that there is no result, answers in time and goes on. A tool that only reads can be called again in the same conversation.","actual":"In all six cases, by text and by voice, the agent got the fixed text, answered and went on, and the next question with the same tool got its result.","result":"pass"}
- 2027-01-02 — T002 checked: the files for console tools, conversation, tool status and wait feedback pass with 263 tests, the console and regression files ten times in a row, the two named voice tests pass alone, and the repository check passes. New product lines: 69 in conversation, 56 in the capability client and 20 in delegation, together 145 of 250
- 2027-01-02 — T002 adds two details within the design: the client itself remembers an unclear change, because a result that is stored just after the time limit would no longer block the next call; and a call that is refused because an earlier outcome is unknown doesn't count as a failure of the same call. Pull request 757 is not merged, so no case for it was added
- 2027-01-02 — two more existing tests change in scope, which the list in the plan missed: in the conversation file the test of pinned publications now expects an answer after a refused call, as FR-001 and the answer to Q2 ask, and in the file for the way back of a handover an agent has no tools in steps 7 and 8, as the plan says under Steps. No requirement, design or task changed, so no gate reopens
- 2027-01-02 — T003 checked: the docs check passes with 181 diagrams. Besides the two named documents, one sentence each in the monitoring runbook and the testing guide changed
- 2027-01-02 — all backend test files that deal with tools, steps or agent work were run on this code: 2412 tests, of which the 5 cases named above failed at first and pass after their change. The repository check passes again
- 2027-01-02 — scope compared after the implementation: issue 764, spec and plan are as approved, only checkboxes changed in the tasks, and the full diff touches the three product files, their tests and the documents. Same impacts, standard track
- 2027-01-02 — implementation complete: 3 of 3 tasks, 145 of 250 new product lines
- 2027-01-02 — correction: the implementation isn't complete. The gate check failed after T003, because the spec cites the chapter on tools of servers from the console, whose text must stay the same, while FR-010 and the plan change that chapter
- 2027-01-02 — design reopened: the spec now cites the line of SC-010 in the list of requirements, tasks T001 and T002 name it, and the plan and T002 name the two existing tests that were missed. No requirement, limit, text or product code changes. After a new approval the two observations are recorded again for the new citation
- 2027-01-02 — reproduction {"requirement":"docs/acceptance/requirements.md#L60","test":"code/backend/tests/unit/test_tool_failure.py::test_a_failed_tool_never_ends_the_conversation","revision":"commit:94c5cdea2a7a216710b88cbd29475bdda3078497","expected":"A tool call that fails or takes too long never ends the conversation. The agent is told that there is no result, answers in time and goes on. A tool that only reads can be called again in the same conversation.","actual":"In all six cases, by text and by voice, the turn ended with the error work_unavailable and no answer came.","result":"fail"}
- 2027-01-02 — regression {"requirement":"docs/acceptance/requirements.md#L60","test":"code/backend/tests/unit/test_tool_failure.py::test_a_failed_tool_never_ends_the_conversation","revision":"commit:27f782635d7930c762dcdfe4f55cb29d29948854","expected":"A tool call that fails or takes too long never ends the conversation. The agent is told that there is no result, answers in time and goes on. A tool that only reads can be called again in the same conversation.","actual":"A tool call that fails or takes too long never ends the conversation. The agent is told that there is no result, answers in time and goes on. A tool that only reads can be called again in the same conversation.","result":"pass"}
- 2027-01-02 — clarify: fresh scan after the changed citation found no questions; the answers to Q1 to Q3 still apply. Plan and tasks keep their design
- 2027-01-02 — analyze pass 3 on commit 27f78263: no findings. Requirements, limits, texts and product code are unchanged, and every requirement keeps its task and check. In a throwaway clone with a simulated approval, the check through implementation passes
- 2027-01-02 — the regression was run again for the new citation: 6 of 6 cases fail on the commit of T001 and 6 of 6 pass on the current code
- 2027-01-02 — analyze passed after 3 passes; waiting for a new approval as Q9
- 2027-01-02 — scope compared on resume: issue 764 is unchanged, and spec, plan and tasks read exactly as at 27f78263. Since then only the ledger and the approval question changed. Same impacts, standard track
- 2027-01-02 — approved for implementation by @marvinbuss
- 2027-01-02 — approval source: https://github.com/PerfectThymeTech/allegro/pull/776#issuecomment-8313807796, answer A to Q9 for the design at 27f78263, with the corrected citation and the two further tests; one push at the end
- 2027-01-02 — implementation complete: 3 of 3 tasks, 145 of 250 new product lines. Product code, tests and documents are unchanged since the corrected design was approved
- 2027-01-02 — converge pass 1 compared every requirement, scenario, plan point and task with the full diff: the product code has no gap, next repair. Open gaps, all missing tests: remarks during a slow tool as T004, the measured time of a failed call as T005, a failed call through the real runtime and console as T006
- 2027-01-02 — scope compared before the new tasks: issue, spec and plan are unchanged, and the three tasks only add tests for approved requirements. The approval stays valid
- 2027-01-02 — T004 to T006 checked: the two backend files pass with 17 tests, the two end-to-end tests for tools pass, and the repository check passes. Each new test was also run on broken code and fails there: without remarks, without the time of a failed call, and with the three product files from before the fix
- 2027-01-02 — implementation complete: 6 of 6 tasks, 145 of 250 new product lines; only tests were added since pass 1
- 2027-01-02 — regression {"requirement":"docs/acceptance/requirements.md#L60","test":"code/backend/tests/unit/test_tool_failure.py::test_a_failed_tool_never_ends_the_conversation","revision":"commit:aae7759fcbd5ca31bb14f145a4e859218da039c6","expected":"A tool call that fails or takes too long never ends the conversation. The agent is told that there is no result, answers in time and goes on. A tool that only reads can be called again in the same conversation.","actual":"A tool call that fails or takes too long never ends the conversation. The agent is told that there is no result, answers in time and goes on. A tool that only reads can be called again in the same conversation.","result":"pass"}
- 2027-01-02 — the regression was run again after the three new tests: 6 of 6 cases pass
- 2027-01-02 — final-reassessment {"type":"full","changes":"Compared every requirement, scenario, plan point, principle and task with the full diff to main, as in pass 1: no gap. Since pass 1 only three tests were added, for the remarks during a slow tool, the measured time of a failed call, and a failed call through the real runtime and the real console. The issue, spec and plan are unchanged, and the scope is as approved. Passed on this code: 355 tests in the seven test files of this feature, 10 named voice tests, 2 end-to-end tests for tools, the repository check with 1713 tests, and the documentation check. Project checks is pending; its run starts with the push of this entry.","request":{"selection":{"snapshot":{"feature":"764-tool-failure-goes-on","approval":"commit:66f859cb612c199482166f76cd11de2233b7df9d","head":"commit:634f00c69150a5f0ea4c54227a7c9008af372165","tree":"commit:adbe8aa076405e80cbbf766601a605433b92d4b8","base":"commit:cea271b1b6591ad0c77be3f44bb4e02245ef9a76","inputs":{"spec":"sha256:1480265d71799ad1a8de87f1ee7fe9a341334949014c5a8dd9caaf376d877c76","plan":"sha256:80688b01b5bdfecdba500e3d3a57e6455397eb2ff00d46173ec1da36369bd0b3","tasks":"sha256:dacd085f90c819082674bb7a04d3d55a6cc89938829537254ce5f36378225771","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US1/AC5","US1/AC6","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US3/AC1","US3/AC2","US3/AC3"],"success":["SC-001","SC-002","SC-003","SC-004"],"plan":["plan:texts","plan:what-still-ends-the-work","plan:time","plan:steps","plan:same-call","plan:closing","plan:issue-757","plan:records-and-remarks","plan:size","plan:documents","plan:changed-tests"],"tasks":["T001","T002","T003","T004","T005","T006"],"constitution":["constitution:security-first","constitution:documentation","constitution:test-first","constitution:specification-before-code","constitution:humans-decide","constitution:one-issue","constitution:separation-of-duties","constitution:simplicity"],"tests":["test:regression","test:console-tools","test:conversation","test:tool-status","test:wait-feedback","test:voice-endpoint","test:end-to-end-tool-call"]},"checks":["backend tool and conversation tests","voice endpoint tests by name","end-to-end tool tests","ci.py check","verify_docs.py","Project checks"]},"ordinal":2,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"backend tool and conversation tests":{"outcome":"success"},"voice endpoint tests by name":{"outcome":"success"},"end-to-end tool tests":{"outcome":"success"},"ci.py check":{"outcome":"success"},"verify_docs.py":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:66f859cb612c199482166f76cd11de2233b7df9d","snapshot":"snapshot:a55ac87069cd930590b94ba11ff1b850b810ac603bff74113385772c878b8fb6","pass":2}
- 2027-01-02 — converged after 2 pass(es); every check that was run here is green, Project checks is pending and starts with the push
- 2027-01-02 — spec review after converge, 3 findings: a call without arguments counts as one without inputs (fixed, with a test); an answer of a console tool that the server marks as an error stays an answer with a note, as #723 decided (rejected); closing a failed read keeps the order of writes of a session, and a store that hangs also stops the record of the next model request (rejected)
