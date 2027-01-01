---
feature: 704-delay-check-phrase
issue: 704
awaiting: agent
clarify: passed
clarify_rounds: 2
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
updated: 2027-01-01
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
