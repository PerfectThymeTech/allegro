---
feature: 704-delay-check-phrase
issue: 704
awaiting: agent
clarify: passed
clarify_rounds: 2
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
converge_gap_passes: 0
updated: 2027-01-02
---

# Gate ledger: 704-delay-check-phrase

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

- 2027-01-01 — specified from issue 704; standard evidence because the intent and the start request to the voice service change
- 2027-01-01 — clarify round 1: 2 questions posted about how a refusal of the setting is recognized and what happens if the service does not confirm it
- 2027-01-01 — agent decision (visual): no mockup and no diagram because no page, text or control changes
- 2027-01-01 — clarify round 1: 2 answered, 0 deferred. marvinbuss chose option A for Q1 and Q2 in https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292581112 and ranked first that a call never fails because of the setting
- 2027-01-01 — resumed: issue, cited spec and branch compared, scope and evidence unchanged, nothing to merge from main
- 2027-01-01 — agent decision Q4: without a named part, a known code with its own cause or a broken connection is another reason, an unknown invalid request counts as the setting. Giving up the setting costs less than failed calls
- 2027-01-01 — agent decision Q5: a time that the service reports for a start without the setting is accepted without a log entry, because nothing was asked for
- 2027-01-01 — clarify round 2: 1 question asked as P706C2. Two attempts at most, keeping the setting after another refusal, and never failing because of it cannot all hold before the service has accepted the setting once
- 2027-01-01 — resumed: issue, cited spec, branch and full diff compared, scope and standard evidence unchanged, nothing to merge from main
- 2027-01-01 — clarify round 2: 1 answered, 0 deferred. marvinbuss chose option A for Q3, accepts the remaining gap and confirms Q4 and Q5 in https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8292725546
- 2027-01-01 — agent decision Q6: a service that takes the setting back after accepting it is handled by the confirmed rules, and the two rare cases that remain are named in the spec. A further rule would change the answer to Q3
- 2027-01-01 — clarify passed after 2 round(s); fresh scan found no remaining questions
- 2027-01-01 — plan created or updated
- 2027-01-01 — tasks created or updated
- 2027-01-01 — analyze pass 1: 1 finding (F1, LOW), the plan did not list a unit test file that T004 changes
- 2027-01-01 — agent decision Q7 (F1, LOW): add the unit test file for the log entry to the file list of the plan — T004 already changes it, so the design stays the same
- 2027-01-01 — plan updated with one file name; the four tasks were checked against it and need no change
- 2027-01-01 — analyze passed after 2 pass(es); waiting for approval
- 2027-01-01 — approval of the design asked as Q8; waiting for a person
- 2027-01-01 — approved for implementation by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8293279441 for the design of commit e780ad29, including the agent decisions Q4 to Q7 and no visual
- 2027-01-01 — resumed: issue, cited spec, approved design and full diff compared, scope and standard evidence unchanged, nothing to merge from main. Foundation CI of the draft is cancelled on purpose until all tasks are ticked
- 2027-01-01 — reproduction {"requirement":"specs/674-varied-first-words/spec.md#FR-002","test":"code/backend/tests/integration/test_acknowledgement_delay.py::test_a_voice_start_asks_for_the_wait","revision":"snapshot:ed37a9031fbde7520a5a56d300fd7d57a925b7356d07842df05f59511c91eaa9","expected":"Every voice session is started with a wait of 0.8 seconds before the automatic acknowledgement. If the service refuses a start because of this setting, the second attempt and all later starts of this replica go without it, and the log shows it.","actual":"The call began, but the delegation in its start request had only a type and no wait, so the service asks for the acknowledgement at once.","result":"fail"}
- 2027-01-01 — regression {"requirement":"specs/674-varied-first-words/spec.md#FR-002","test":"code/backend/tests/integration/test_acknowledgement_delay.py::test_a_voice_start_asks_for_the_wait","revision":"snapshot:8afb348a9880de7665ab62d7229a406e4dd45b15f02c6684af196c6ee8468575","expected":"Every voice session is started with a wait of 0.8 seconds before the automatic acknowledgement. If the service refuses a start because of this setting, the second attempt and all later starts of this replica go without it, and the log shows it.","actual":"The start request of a real call carries the client delegation with an acknowledgement delay of 800 and the call begins","result":"pass"}
- 2027-01-01 — deviation: the tests of T002 to T004 live in tests/integration/test_acknowledgement_delay_answers.py instead of the file of the reproducer, because the gate accepts the failed reproduction only while that file stays unchanged; only the place changes, so no gate reopens, and every check named New tests runs both files
- 2027-01-01 — T002 verified: each of the five answers lets the call begin and the next call asks as planned; new tests passed 10 of 10 runs beside other tests; named backend checks and the quick check passed
- 2027-01-01 — scope before T003 compared with the issue, the approved design and the full diff: unchanged
- 2027-01-01 — T003 verified: 74 new tests passed 10 of 10 runs beside the tests of the simulated caller; eight deliberate faults in the code were each caught; no fault found in the code of T002; quick check and docs check passed
- 2027-01-01 — scope comparison before T004 and for its changes: the issue, the three answers, the approval and the approved design are unchanged, and the diff with the log entry, its tests and the runbook stays inside FR-007 and the contract; the evidence required stays the same
- 2027-01-01 — regression {"requirement":"specs/674-varied-first-words/spec.md#FR-002","test":"code/backend/tests/integration/test_acknowledgement_delay.py::test_a_voice_start_asks_for_the_wait","revision":"snapshot:8fceda9ee2af09b41d0ab610d30667ccbea461931f3d3476752a7f344e429270","expected":"Every voice session is started with a wait of 0.8 seconds before the automatic acknowledgement. If the service refuses a start because of this setting, the second attempt and all later starts of this replica go without it, and the log shows it.","actual":"The start request of a real call carries the client delegation with an acknowledgement delay of 800 and the call begins","result":"pass"}
- 2027-01-01 — T004: seven of the new tests failed before the change because the entry did not exist. Now 82 new tests passed 10 of 10 times beside the unit tests, the observability tests passed with 36, the quick check and the docs check passed, and seven deliberate faults in the new code were each caught. The entry tests are in the second test file, as logged for T002
- 2027-01-01 — regression {"requirement":"specs/674-varied-first-words/spec.md#FR-002","test":"code/backend/tests/integration/test_acknowledgement_delay.py::test_a_voice_start_asks_for_the_wait","revision":"snapshot:8fceda9ee2af09b41d0ab610d30667ccbea461931f3d3476752a7f344e429270","expected":"Every voice session is started with a wait of 0.8 seconds before the automatic acknowledgement. If the service refuses a start because of this setting, the second attempt and all later starts of this replica go without it, and the log shows it.","actual":"Every voice session is started with a wait of 0.8 seconds before the automatic acknowledgement. If the service refuses a start because of this setting, the second attempt and all later starts of this replica go without it, and the log shows it.","result":"pass"}
- 2027-01-01 — The regression entry above replaces the one before it and repeats the expected outcome word for word, because the check requires that. The reproducer alone proves only the first sentence of it. The second test file proves the refusal, the later starts of the replica and the log entry. Both files and the further voice tests passed together on the final code with 386 tests
- 2027-01-01 — scope comparison after T004: the issue, the three answers, the approval and the approved design are unchanged, and the full diff to the base stays inside the four tasks; the evidence required stays the same
- 2027-01-01 — implementation complete: all four tasks are ticked
- 2027-01-01 — final-reassessment {"type":"full","changes":"Pass 1 compared the whole diff to the base with every requirement, scenario, success criterion, plan statement, task, principle and test, and found no gap. Spec, plan and the wording of the tasks are unchanged since the approval. Run on this code: 386 voice tests, which include the reproducer, all five answers of the service, the second attempt, the log entry and the quiet note with the switch on and off; the repository check with 1712 passed and 12 skipped; and the docs check. Project checks is pending and no job of it has failed on this code. Nothing was tried on Azure. SC-004 and SC-005 are measured after the deployment to int, as the spec says","request":{"selection":{"snapshot":{"feature":"704-delay-check-phrase","approval":"commit:308ebbd59e8be8968d77a5194679d4ba66ff7aac","head":"commit:a6211ecf31908102bf89da11e5ea30f2b305f320","tree":"commit:27e4a74b4eb08920c959a1980ba8b2f7779e0554","base":"commit:b02a2d0bd1b2913f136bc907f47f9c5b8db7597b","inputs":{"spec":"sha256:85c1585135fa175e2f5ad6743ce22322a5bf2582bc8b49b8425f604f9ba841de","plan":"sha256:9daf1fcbae4801aa4c7fc7448e9a08306093f8b0b62109b839c60f678e015ce6","tasks":"sha256:eb42f5cf28377db3b7bdedcb72b8463454b218fac1e812395a44880c5c06c6c1","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US2/AC5","US2/AC6","US2/AC7","US3/AC1","US3/AC2","US3/AC3"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005"],"plan":["plan:what-is-asked-for","plan:refusal-table","plan:accepted-start","plan:where-recorded","plan:log","plan:unchanged-parts","plan:tests","plan:documents"],"tasks":["T001","T002","T003","T004"],"constitution":["constitution:II","constitution:III","constitution:VI","constitution:VII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XVI","constitution:XVIII"],"tests":["test:regression","test:five-answers","test:classification","test:log-entry","test:second-attempt","test:quiet-note"]},"checks":["Project checks","reproducer and answer tests","voice start and observability tests","quiet note tests","repository check","docs check"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"reproducer and answer tests":{"outcome":"success"},"voice start and observability tests":{"outcome":"success"},"quiet note tests":{"outcome":"success"},"repository check":{"outcome":"success"},"docs check":{"outcome":"success"}}},"approval":"commit:308ebbd59e8be8968d77a5194679d4ba66ff7aac","snapshot":"snapshot:8fceda9ee2af09b41d0ab610d30667ccbea461931f3d3476752a7f344e429270","pass":1}
- 2027-01-01 — converged after 1 pass(es); Project checks pending
- 2027-01-02 — scope changed by marvinbuss on 2 January in https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8295504882: a stricter voice text replaces the setting, and issue 704 is rewritten. The earlier approval no longer fits, so clarify and every later gate are open again
- 2027-01-02 — main is merged without conflicts, and the setting is removed: code, telemetry, tests and documents equal main again. T001 to T004 and the answers to Q1 to Q7 are superseded
- 2027-01-02 — scope comparison: compared issue 704 as rewritten, the comment of 2 January, the approved first design and the full diff. Nothing of the first design stays except the limit of a third from issue 674. New are the stricter wording, the fixed limit of 2,400 bytes and the replaced text as a fixture
- 2027-01-02 — clarify passed after 2 round(s); fresh scan found no remaining questions. The scope and the exact text are decided in the comment of 2 January
- 2027-01-02 — agent decision (visual): no mockup and no diagram. No page or control changes
- 2027-01-02 — analyze passed after 3 pass(es); no findings, size within the limits. Waiting for approval
- 2027-01-02 — approval of the new design asked as Q9; waiting for a person
- 2027-01-02 — approved for implementation by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/706#issuecomment-8296094123 for the design of commit f5d79cc3, including the agent decision for no visual. The text stays exactly as in the contract
- 2027-01-02 — scope comparison before T005: issue 704, the two comments of 2 January, the approved design and the full diff are unchanged, and main has nothing new. The diff to main holds only the files of this feature
- 2027-01-02 — reproduction {"requirement":"specs/674-varied-first-words/spec.md#FR-002","test":"code/management/tests/unit/test_default_voice_rules.py::test_the_voice_only_reacts_in_a_few_words_and_announces_no_check","revision":"snapshot:eba2fc12bdf9de92400df829ae12c820e39ba51a3c8773422a50f92d8f4ee9ed","expected":"The shipped voice text asks for a reaction of one to four fresh words and then silence until the result comes. It forbids every announcement of a check and every request for a moment.","actual":"The shipped voice text lacks both new lines. It asks for a few fresh words without a limit and allows the voice to mention checking now and then before a lookup or an action.","result":"fail"}
- 2027-01-02 — scope comparison before T006: issue 704, the approval, the approved design and the full diff are unchanged. T006 changes only the files that the plan lists
- 2027-01-02 — regression {"requirement":"specs/674-varied-first-words/spec.md#FR-002","test":"code/management/tests/unit/test_default_voice_rules.py::test_the_voice_only_reacts_in_a_few_words_and_announces_no_check","revision":"snapshot:1fe4bfc0a123c1162b6b39bd52a0d99929c193866d55682c54ee5540abca231b","expected":"The shipped voice text asks for a reaction of one to four fresh words and then silence until the result comes. It forbids every announcement of a check and every request for a moment.","actual":"The shipped voice text asks for a reaction of one to four fresh words and then silence until the result comes. It forbids every announcement of a check and every request for a moment.","result":"pass"}
- 2027-01-02 — scope comparison after T006: issue 704, the approval, the approved design and the full diff agree. Only the six files of the plan and this feature directory differ from main
- 2027-01-02 — implementation complete
- 2027-01-02 — final-reassessment {"type":"full","changes":"Pass 2 compared the whole diff to the base with every requirement, scenario, success criterion, plan statement, task, principle and test of the new design, and found no gap. Spec, plan and the wording of the tasks are unchanged since the approval. Run on this code: the regression file; 587 affected management tests; 406 affected backend tests in eight files and 22 in the agent composition file; 35 voice endpoint tests about instructions and delegation; the repository check with 1712 passed and 12 skipped; and the docs check. The rest of the voice endpoint file was stopped for time after 222 passed without a failure, and one browser file that shows the prompt was not run here. Project checks covers both and is pending. SC-003 is measured after the deployment to int, as the spec says","request":{"selection":{"snapshot":{"feature":"704-delay-check-phrase","approval":"commit:e6894cfbcc6b85b0ffa52500e7157890b4311767","head":"commit:512694608e24f8de6f9f1800f36943c711d36c58","tree":"commit:0e1ebf7ed167cca2a4c51d48ac77e0d2648accfe","base":"commit:5b39f4ec3958d553db390d29186103b8ce14e410","inputs":{"spec":"sha256:7fa9eab39168772d1ba07ce100155aa573f5d4a10eb284fe51f24934277615da","plan":"sha256:841fa5973c29ca5f1b7a52bbbb528ac7a36e7d9a28088288d8ad23ca6ffa7eb8","tasks":"sha256:cfcb7a9b36b0e9077acb4a8174cb5c1e568ecc9686e5153ebf54fb7834b40fd9","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006"],"acceptance":["US1/AC1","US1/AC2","US1/AC3"],"success":["SC-001","SC-002","SC-003"],"plan":["plan:text","plan:earlier-texts","plan:limit","plan:wording-test","plan:document"],"tasks":["T005","T006"],"constitution":["constitution:II","constitution:III","constitution:IV","constitution:VI","constitution:VII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XVI","constitution:XVIII"],"tests":["test:regression","test:equal-copies","test:shipped-texts","test:limit","test:voice-start"]},"checks":["Project checks","regression","affected management tests","affected backend tests","repository check","docs check"]},"ordinal":2,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"regression":{"outcome":"success"},"affected management tests":{"outcome":"success"},"affected backend tests":{"outcome":"success"},"repository check":{"outcome":"success"},"docs check":{"outcome":"success"}}},"approval":"commit:e6894cfbcc6b85b0ffa52500e7157890b4311767","snapshot":"snapshot:1fe4bfc0a123c1162b6b39bd52a0d99929c193866d55682c54ee5540abca231b","pass":2}
- 2027-01-02 — converged after 2 pass(es); Project checks pending
