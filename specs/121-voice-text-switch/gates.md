---
feature: 121-voice-text-switch
issue: 121
awaiting: agent
clarify: passed
clarify_rounds: 4
plan: done
tasks: done
analyze: passed
analyze_passes: 7
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 2
converge_gap_passes: 1
updated: 2027-01-02
---

# Gate ledger: 121-voice-text-switch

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

- 2027-01-02 — agent decision (visual): one text button with an icon next to the microphone, and a switch line that looks like the line for a change of the agent — the issue names both
- 2027-01-02 — clarify round 1: 4 question(s) posted
- 2027-01-02 — clarify round 1: 4 answered, 0 deferred, all with option A by marvinbuss in comment 8304865724 of pull request 729
- 2027-01-02 — scope compared on resume: the issue and the draft are unchanged; the answers only make requirements more exact
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — independent review of privacy and access finished: nothing critical or high, the points for the smallest version are in the design, see research.md
- 2027-01-02 — plan drafted in full; a trial copy of the smallest version has 410 new lines of product code, the whole feature needs about 885
- 2027-01-02 — clarify reopened: the whole feature does not fit into 400 lines, so a person decides the scope before the plan is final
- 2027-01-02 — clarify round 2: 1 question(s) posted
- 2027-01-02 — existing tests on the trial copy: 771 of 774 console tests pass and the other 3 need the new link field; the runtime tests were cut off without a failure, so that part is not proven
- 2027-01-02 — scope compared on resume: the issue is unchanged; the answer to Q5 makes the scope smaller than the issue, and nothing outside it was added; the track stays high-risk
- 2027-01-02 — clarify round 2: 1 answered, 0 deferred; Q5 with option A by marvinbuss in comment 8305565217 of pull request 729, at most 460 new lines and no issue for the other parts for now
- 2027-01-02 — agent decision Q6 (clarify): without a message after the switch there is only the entry of the call — an empty text entry would be a conversation that never took place
- 2027-01-02 — clarify passed after 3 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan final for option A of Q5: 410 lines counted in the trial, 50 in reserve, 460 at most
- 2027-01-02 — tasks created or updated
- 2027-01-02 — plan extended before analyze: the published schema of the records gets version 1.4.0 with the link, and the recovery names the steps for an older runtime
- 2027-01-02 — analyze started for the smaller scope
- 2027-01-02 — analyze pass 1: 9 findings with an independent check of the design against the code: 3 HIGH, 5 MEDIUM, 1 LOW; the HIGH ones go to the maintainer
- 2027-01-02 — agent decision Q10 (F4, MEDIUM): every later save keeps the fingerprint and the id of the call — otherwise the version check is lost after the first text turn
- 2027-01-02 — agent decision Q11 (F5, MEDIUM): the writer looks whether the text entry exists — typed words in the history are no proof, because condensing removes them
- 2027-01-02 — agent decision Q12 (F6, MEDIUM): the first task also creates the service in composition.py — the check for unused modules refuses a module that only tests import
- 2027-01-02 — agent decision Q13 (F7, MEDIUM): tests for the time limit, a reload and a finished tool are named in the tasks — the spec asks for them
- 2027-01-02 — agent decision Q14 (F8, MEDIUM): the plan names the contract test of the published schema, which changes too — it was missing in the list of changed tests
- 2027-01-02 — agent decision Q15 (F9, LOW): the data model says that the number of switches stays 0 on both entries — each entry has one channel
- 2027-01-02 — tasks adapted to the decisions of analyze pass 1; no task was added or removed
- 2027-01-02 — analyze pass 2: fresh check of the design against the code by the same independent agent and my own full look: F1, F2 and F3 stay open, new are F10 and F11 (HIGH), F12, F13 and F14 (MEDIUM) and F15 (LOW)
- 2027-01-02 — agent decision Q16 (F12, MEDIUM): if the place of the call isn't free yet, the button tries again with the same conversation — the runtime can end a call before its cleanup is complete
- 2027-01-02 — agent decision Q17 (F13, MEDIUM): if creating the text entry is refused because it exists, the writer reads it once more and continues it — a look can miss an entry that was just written
- 2027-01-02 — agent decision Q18 (F14, MEDIUM): the button is directly next to the microphone, as the issue and the spec say — the plan had put it in a row below
- 2027-01-02 — agent decision Q19 (F15, LOW): a test counts the runs of a finished tool — the spec says that a step that already ran isn't repeated on its own
- 2027-01-02 — analyze pass 3: full look at the corrected documents; only the five HIGH findings F1, F2, F3, F10 and F11 are left, nothing new
- 2027-01-02 — analyze pass 3: 5 finding(s) posted as questions, as the three choices Q7, Q8 and Q9
- 2027-01-02 — scope compared on resume: the issue is unchanged; the answers to Q7, Q8 and Q9 make the requirements for saving more exact, and the limit is now 500 new lines; no impact was added and the track stays high-risk
- 2027-01-02 — analyze round 3: Q7, Q8 and Q9 answered with option A by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8306149937, who also confirmed the ten settled points and set the limit to 500 new lines
- 2027-01-02 — clarify, plan and tasks reopened: the three answers change the spec and the design
- 2027-01-02 — clarify passed after 4 round(s); fresh scan after the three answers found no remaining questions
- 2027-01-02 — plan and tasks adapted to Q7, Q8 and Q9: 460 to 485 new lines by estimate, 500 at most; the tasks keep their numbers
- 2027-01-02 — analyze pass 4, with an independent agent that read the design and the code: nothing CRITICAL or HIGH, five MEDIUM and two LOW findings, each confirmed in the code
- 2027-01-02 — agent decision Q20 (F16, MEDIUM): words that were accepted but are not in the history yet count as something new — the runtime waits for a moment before it adds them, and they would be lost
- 2027-01-02 — agent decision Q21 (F17, MEDIUM): the runtime reads on while it saves, and only one switch runs at a time — otherwise End and a lost connection are noticed up to 4 seconds late, and a slow playback can break the call
- 2027-01-02 — agent decision Q22 (F18, MEDIUM): if the service has begun to end the call while it is being saved, this end wins and no id is sent — this is the answer to Q9
- 2027-01-02 — agent decision Q23 (F19, MEDIUM): the call ends with the steps of today in their order — the order that the plan had named loses the timing of the last turn
- 2027-01-02 — agent decision Q24 (F20, MEDIUM): End, leaving the page and hiding it close the try for good — otherwise text could start after the person had left
- 2027-01-02 — agent decision Q25 (F21, LOW): the manual check in int is due before the release and not before the merge — plan and tasks contradicted each other, and the feature is in int only after the merge
- 2027-01-02 — agent decision Q26 (F22, LOW): the data model says that only words that were not saved are deleted after a lost connection — the old line contradicted the copy of a try
- 2027-01-02 — plan and tasks adapted to Q20 to Q26: 470 to 505 new lines by estimate, the limit stays 500
- 2027-01-02 — analyze pass 5, a fresh pass by the independent agent and my own: nothing CRITICAL or HIGH, one MEDIUM and one LOW finding
- 2027-01-02 — agent decision Q27 (F23, MEDIUM): the two success criteria that are checked by hand stay outside the numbered tasks, with their pass criteria named — a task that can only be ticked after the merge would keep the feature from ever being finished
- 2027-01-02 — agent decision Q28 (F24, LOW): the quickstart says separately what the runtime and the page do when a person leaves while the call is being saved — the old line promised that no id arrives
- 2027-01-02 — analyze pass 6: the independent agent found nothing; my own check found one MEDIUM point, F25, because the evaluation runs exist by now and the plan did not say why they are not used
- 2027-01-02 — agent decision Q29 (F25, MEDIUM): written conversations with pass criteria, done by hand in int before the release, are the evaluation of the agent behavior — the evaluation runs know only one channel for each conversation, and the issue leaves out simulated callers that switch
- 2027-01-02 — tasks checked against the changed plan: nothing to change, because no product code, test or line count is affected
- 2027-01-02 — analyze passed after 7 pass(es); waiting for approval
- 2027-01-02 — approval question Q30 posted for the design at cb441ee7
- 2027-01-02 — approved for implementation by @marvinbuss: answer A to Q30 in https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8306614377 for the design at cb441ee7, confirming Q20 to Q29 and Q6
- 2027-01-02 — limit raised by the same comment: 560 new lines of product code instead of the 500 in the plan and the tasks, above that the work stops and the maintainer is asked. The approved text stays as it is, because changing it would reopen the approval
- 2027-01-02 — scope compared before implementation: the issue, the approved design and the branch are unchanged, and no product code exists yet
- 2027-01-02 — T001 done: the copy of a call is stored as a text conversation. 32 tests pass, run ten times, and 327 tests of the voice conversation next to it pass. Counted so far: 190 of 560 new lines. Scope compared before T002: unchanged.
- 2027-01-02 — T002 done: the agent of the call goes on by text, only for its owner and only with the version of the call. The tests failed first, because another version was accepted and because the agent said a second time that it is an AI. The design did not name the second point; spoken words of the call now count as said, which needs three lines and changes nothing for typed conversations. 29 tests of the task and the complete quick check with 1712 tests pass. Scope compared with the issue and the approved design: unchanged.
- 2027-01-02 — T003 done: the runtime accepts the switch, stores the call and ends it with the id. The tests failed first. All 522 endpoint tests and the tests of records, of the end of a call and of simulated callers passed, run in parts because one long run hit its time limit of ten minutes; the first 410 endpoint tests ran before a last type fix of four lines that only touches the switch, and the tests of the switch and of the log event ran again after it. The connection tests passed ten times. The documents check passed. Scope compared with the issue and the approved design: unchanged.
- 2027-01-02 — T004 done: the console carries the switch, a failed switch and the id, and a text test can be given the conversation of a call and then asks for no greeting. An application is refused in the console: the runtime gets a ping instead of the switch, which keeps the order of the messages, and its answer becomes the refusal. 7 of 16 new tests failed first for the expected reasons; all 16 passed ten times, and 331 tests next to them pass. Every part of the quick check passes for T003 and T004, the last lint finding, one line that was too long, being corrected afterwards. Counted: 333 of 560 new lines. Scope compared: unchanged.
- 2027-01-02 — paused after T004: session time budget
- 2027-01-02 — resumed: T005
- 2027-01-02 — The maintainer raised the limit to 600 new lines of product code and confirmed that an agent says only once in a conversation that it is an AI, see https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8307558535. Plan and tasks keep their text. Scope compared before T005: issue, approved design and diff are unchanged.
- 2027-01-02 — T005 done: Test Lab has the button Switch to text next to the microphone, the notice before the switch, the line in the thread and going on by text. The new browser tests failed first because the button was missing. All 15 passed twelve times in a row, three runs at a time, and 254 tests pass in the files of the task and the unit tests of the console control. The quick check and the docs check pass. One addition that the plan does not name: the console control lets text start after a call whose place is not confirmed free yet, and lets a text start that never got a session try again, which the approved retry needs. Every other start still waits for the confirmation, and the runtime still lets only one channel in. Seven other browser test files that open Test Lab have not run yet on this change. Product code so far: 481 of 600 lines.
- 2027-01-02 — T006 done: the entry of the call and the entry of the text name each other, and the id is sent only in the detail and only on request. The new tests failed first because the field was missing. All 302 tests in the files of the task pass, and so do the quick check and the docs check. The entry of the text starts with its first message; if the store already has one that the first look missed, the turn continues it. Scope compared for T006: issue, approved design and diff are unchanged, and nothing beyond the task was added. Product code so far: 540 of 600 lines.
- 2027-01-02 — paused after T006: session time budget
- 2027-01-02 — resumed: T007. The maintainer kept the limit of 600 new lines and confirmed that text may start before the place of the call is confirmed free, see https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8308579058. Scope compared before T007: issue, approved design and diff are unchanged.
- 2027-01-02 — T007 done: in Conversations, the end of the call and the start of the text each have a line with a button that opens the other entry. The new tests failed first because the event behind the button was missing. All 221 tests in the four files of the task pass, the new keyboard test passed in 12 runs with three at a time, and the quick check and the docs check pass. New lines of product code so far: 570 of 600.
- 2027-01-02 — Scope compared before T008: issue, approved design and diff are unchanged. The review agent found nothing critical, high or medium in T001 to T006, and two low points that touch FR-014 and FR-010. Both get a failing test and a repair.
- 2027-01-02 — T008 done: the independent review of the real code found nothing critical, high or medium and four low points, all repaired with a test first and read again by the same agent without a new finding. The tests of T001 to T007 pass: 224 in the runtime and 398 in the console. 153 browser tests of Test Lab pass, the changed test of a call that ends during the save passed in 12 runs, three at a time, and the quick check and the docs check pass. 585 of 600 new lines of product code
- 2027-01-02 — scope compared for the final diff: the issue, the approved design and the answers of the maintainer up to the limit of 600 lines against all changed files. Only voice to text with two entries that name each other is built. Scope and impacts are unchanged, no gate reopens
- 2027-01-02 — implementation complete
- 2027-01-02 — paused after T008: session time budget. Next is the first converge pass, which needs the result of the full suite in Project checks
- 2027-01-02 — resumed: first converge pass. The maintainer set the limit to 640 new lines and confirmed the two points that stay as they are, PR comment of 2 January
- 2027-01-02 — scope reassessed before converge pass 1: the issue, the approved design at 9f8aed08 and the answers of marvinbuss up to the limit of 640 new lines were compared with the full diff; the design has no drift and the scope is unchanged
- 2027-01-02 — converge pass 1 on 4e4b911f: two gaps, both only missing tests, next is repair. HIGH for US1 AC1: no test runs the switch through both real applications, now T009. LOW for FR-014: no test proves the time of a failed switch, now T010. Project checks still running, no job failed
- 2027-01-02 — T009 done: a journey through both real applications speaks, switches and writes. It passed 15 times, 9 of them under load, and fails if the words of the call get lost or if text says a second time that it is an AI
- 2027-01-02 — T010 done: a failed switch is checked for its time in the log. Also added before pass 2: the copy that a failed try leaves is checked for its expiry per FR-011, which no test had proved
- 2027-01-02 — final-reassessment {"type":"full","changes":"Compared issue 121, the approved design at 9f8aed08 and the answers of marvinbuss up to the limit of 640 new lines with the full diff to main: 585 new lines of product code, only voice to text with two entries that name each other. Since pass 1 only tests, ticks and the ledger changed, scope and impacts are unchanged. All keys are met, T009 and T010 close the two gaps. Evidence on d93e087f: quick check 1712 passed and 12 skipped, docs check with 178 diagrams, switch tests 76 in the runtime and 52 in the console, journey file 33 passed. Project checks is pending: the run for 4e4b911f had no failed job when it was last looked at, https://github.com/PerfectThymeTech/allegro/actions/runs/53313478506","request":{"selection":{"snapshot":{"feature":"121-voice-text-switch","approval":"commit:9f8aed08950f880ebd8c27e21b67fe0afa9fd0bc","head":"commit:d93e087fb0313b6c0dca7b4ba606e18fd02c2590","tree":"commit:f144b670d4f0a4dbde8ed0d53d3b689e80171b20","base":"commit:28cf0af6dd74e31d1c20581155cde65e28ff1a7c","inputs":{"spec":"sha256:0e3bd34427551105f5fee2d213092516e61507f805f07275ac44b38adb744e6d","plan":"sha256:09c40d612129e14f84247267c5be998f8319220ba85fd94bf6a93ee5d325c6ed","tasks":"sha256:9229b122e6a50f26d5fcb772e8dd76027ee6ee7bb5486db1270250242da619ce","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-006","FR-007","FR-009","FR-010","FR-011","FR-012","FR-013","FR-014"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US2/AC1","US2/AC2","US2/AC3"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005"],"plan":["plan:copy","plan:store-and-compare","plan:go-on","plan:entries","plan:log","plan:schema","plan:documents","plan:start-end-slot","plan:interaction","plan:risk-and-recovery"],"tasks":["T001","T002","T003","T004","T005","T006","T007","T008","T009","T010"],"constitution":["constitution:azure-first","constitution:security-first","constitution:documentation","constitution:bounded-services","constitution:python-and-reflex","constitution:real-time-calls","constitution:structured-logging","constitution:infrastructure-as-code","constitution:test-first","constitution:specification-first","constitution:human-decisions","constitution:one-feature","constitution:separation-of-duties","constitution:supply-chain","constitution:simplicity","constitution:accessible-frontends","constitution:evaluated-agents"],"tests":["test:runtime-switch","test:console-switch","test:browser-switch","test:linked-entries","test:conversations-page","test:observability","test:end-to-end-switch"]},"checks":["Project checks","ruff-mypy-and-repository-checks","docs-check","switch-tests","end-to-end-journey"]},"ordinal":2,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"ruff-mypy-and-repository-checks":{"outcome":"success"},"docs-check":{"outcome":"success"},"switch-tests":{"outcome":"success"},"end-to-end-journey":{"outcome":"success"}}},"approval":"commit:9f8aed08950f880ebd8c27e21b67fe0afa9fd0bc","snapshot":"snapshot:a42d09167a15291fb4588379c7bc5fe2b137f9636be4a9386ff541aee259fae5","pass":2}
- 2027-01-02 — converged after 2 pass(es); Project checks pending
- 2027-01-02 — the maintainer defers the reviews of the affected owners for security and privacy (constitution X, one person in int) in https://github.com/PerfectThymeTech/allegro/pull/729#issuecomment-8311412719. Owner of both is the maintainer. The switch exists only in Test Lab of Console v2, which is off by default and which Terraform refuses outside int; the deployment of the images to int is the activation. Proof: the Terraform tests of Console v2, and the tests that nothing is stored without the switch. Undo: the runbook. Activation issue: #297, where the review of the design and the built code by an independent agent is recorded. The owners review before anybody else gets access, before real callers and before any other environment
- 2027-01-02 — review of 4f34e2bc: after the switch, Test Lab shows the agent of the call and no longer the first agent of the version, and a first message that comes before the call is closed says so; two browser tests that fail on the old code, all 17 of the file pass. About 8 new lines of product code
- 2027-01-02 — review of c1715f81: the console passes a switch on only with Console v2, so the setting that the deferral names also closes the way on the server, and without a switch no conversation can go on; the service names the agent that goes on directly before the end, also if a handover was stored just then. Tests first; 61 tests of the service and 124 of the console pass
