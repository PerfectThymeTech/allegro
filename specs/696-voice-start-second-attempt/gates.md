---
feature: 696-voice-start-second-attempt
issue: 696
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
implement: in-progress
converge: pending
converge_passes: 2
converge_gap_passes: 1
updated: 2027-01-01
---

# Gate ledger: 696-voice-start-second-attempt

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

- 2027-01-01 — specified from issue 696; standard evidence because the intent, the log and the stored record of a call change
- 2027-01-01 — clarify round 1: 3 question(s) posted
- 2027-01-01 — clarify round 1: 3 answered, 0 deferred
- 2027-01-01 — agent decision (clarify): no second attempt if the first connection can't be closed — otherwise two connections of one call could be open at once
- 2027-01-01 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-01 — spec corrected before the plan: a trial outside the repository showed that two existing tests expect a single connection, not one (SC-004); no requirement or answer changed, clarify reopened for a fresh scan
- 2027-01-01 — clarify passed again after the correction of SC-004; fresh scan found no remaining questions
- 2027-01-01 — plan created with research, data model, contract and quickstart; the design was tried in a copy outside the repository
- 2027-01-01 — tasks created: 4 tasks in 3 story phases
- 2027-01-01 — analyze pass 1: 4 findings, none above MEDIUM, all fixed as agent decisions
- 2027-01-01 — agent decision Q4 (C1, MEDIUM): T003 also proves the ten seconds for both attempts together and that a call whose connection breaks after it began opens no other connection — no task named these parts of FR-003 and User Story 2
- 2027-01-01 — agent decision Q5 (I1, LOW): research and data model now state the results for a cancelled start and an unknown second write — both were tried in the copy after the research was written
- 2027-01-01 — agent decision Q6 (U1, LOW): T004 also corrects the runbook sentence that every diagnostic event names a failed session — the new entry can name a start that worked
- 2027-01-01 — agent decision Q7 (I2, LOW): the file list of the plan names the log test that T004 already uses — the tasks stay the same
- 2027-01-01 — agent decision Q8 (plan): a fixed list of six codes counts as a refused sign-in — no published list of the codes of the service was found, and a missing code only costs one useless attempt
- 2027-01-01 — agent decision Q9 (plan): a connection that our side ends because of a malformed or too large frame counts as an invalid answer, without a second attempt — FR-002 excludes invalid answers
- 2027-01-01 — plan file list corrected; tasks checked against it and unchanged by that
- 2027-01-01 — agent decision Q10 (clarify): no second attempt if the first connection can't be closed — the entry of the clarify round above, now with an ID
- 2027-01-01 — analyze passed after 2 pass(es); waiting for approval
- 2027-01-01 — approval question Q11 posted for the design revision 34210c6
- 2027-01-01 — approved for implementation by @marvinbuss: answer Q11 A for the design revision 34210c6, https://github.com/PerfectThymeTech/allegro/pull/697#issuecomment-8284272944; also confirms the agent decisions Q4 to Q10
- 2027-01-01 — scope compared on resume: issue 696, the cited contracts and the approved design are unchanged, and the branch holds only feature artifacts; the same comment says that Project checks of a draft is stopped until all tasks are ticked and is recorded as pending
- 2027-01-01 — reproduction {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#phase-aware-deadline-policy","test":"code/backend/tests/integration/test_live_second_attempt.py::test_a_call_begins_after_one_refusal_and_ends_as_normal","revision":"snapshot:079ff84e0aae5f5df224630a1be4768cb806a3f4138c4257414d3794e6be5ca1","expected":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","actual":"After one refusal with model_not_deployed the call got an error with upstream_unavailable instead of ready, and there was no second attempt.","result":"fail"}
- 2027-01-01 — T001 corrected: the reproducer stopped the call while the greeting still ran, so the log first had a pending cleanup; 24 of 80 calls without any refusal showed the same, and none of 80 refused starts did once the test waits for the greeting; it still fails on the old code for the named reason only
- 2027-01-01 — reproduction {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#phase-aware-deadline-policy","test":"code/backend/tests/integration/test_live_second_attempt.py::test_a_call_begins_after_one_refusal_and_ends_as_normal","revision":"snapshot:4d55786d01e0d1e2140f4fcbcb8ad936f50d1549a91f5fbe744ca5e135308052","expected":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","actual":"After one refusal with model_not_deployed the call got an error with upstream_unavailable instead of ready, and there was no second attempt.","result":"fail"}
- 2027-01-01 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#phase-aware-deadline-policy","test":"code/backend/tests/integration/test_live_second_attempt.py::test_a_call_begins_after_one_refusal_and_ends_as_normal","revision":"snapshot:2e75d45dc3f220885ea52de7495109409827a79fdf05421c3613f593b3681d7e","expected":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","actual":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","result":"pass"}
- 2027-01-01 — T002: the further tests are in code/backend/tests/integration/test_live_second_attempt_limits.py, a new file beside the reproducer, because the repair evidence holds only while the file of the reproducer stays as it was when it failed; the tests themselves are as T002 names them, and T003 and T004 use the new file too
- 2027-01-01 — T002 done: the reproducer passes unchanged and the new file has 30 passing tests, also in ten repeated runs with two at a time before the split; the admission and slot release files have 167 passing tests and the quick check 1712. In the two changed admission tests two counters had to follow the second attempt besides the number of connections: two attempts are recorded and the first is settled as unconfirmed
- 2027-01-01 — scope check before and after T003: the issue, the approved design and the diff still agree; T003 adds tests only, and no product code had to change
- 2027-01-01 — T003: the two feature test files passed ten times, two runs at a time, with 44 tests each; the admission tests and the quick check passed. For FR-009 a record on its second voice attempt, written by this branch, was read by the store code of the main branch without an error, in a scratch directory
- 2027-01-01 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#phase-aware-deadline-policy","test":"code/backend/tests/integration/test_live_second_attempt.py::test_a_call_begins_after_one_refusal_and_ends_as_normal","revision":"snapshot:a1da7ca0f7b1131001f35de661f47577800d36697078cca9299f54913eafb8b7","expected":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","actual":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","result":"pass"}
- 2027-01-01 — scope check before and after T004: the issue, the approved design and the diff still agree; the log entry has the form of the approved contract
- 2027-01-01 — T004: its new tests failed first because the entry was missing and pass now; the two feature test files, the observability, admission and slot release tests passed with 252 tests, and the quick check passed with 1712. The docs check needs Chromium, which this session has not prepared, so Project checks runs it
- 2027-01-01 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#phase-aware-deadline-policy","test":"code/backend/tests/integration/test_live_second_attempt.py::test_a_call_begins_after_one_refusal_and_ends_as_normal","revision":"snapshot:f445358b6dd52912894c6242c8b44aaae41a33367cf3f28e4e953afcae5a05ce","expected":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","actual":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","result":"pass"}
- 2027-01-01 — implementation complete
- 2027-01-01 — converge pass 1: compared the whole diff with the spec, plan, tasks and constitution. One gap, critical because constitution III requires matching documentation: docs/runbooks/scaling.md still says that a voice session makes exactly one Live attempt. Next is the repair as T005. The task is in scope and changes no requirement, design or approved task
- 2027-01-01 — T005: the scaling runbook now describes one Live attempt, or two after a failed start. The table in docs/capacity.md keeps its text, because it records what feature 007 declared and measured at that time. The quick check passed; the docs check needs Chromium and runs in Project checks
- 2027-01-01 — scope check after T005: documentation only; the issue, the approved design and the diff agree; implementation complete
- 2027-01-01 — correction of the T005 entry: its quick check had failed when that entry was written, and the entry said passed by mistake. The type check found no error, but its hook stops when a file changes meanwhile, and other commands of this session were writing to the feature directory. Run again alone on the commit of T005, the quick check passed with 1712 tests
- 2027-01-01 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#phase-aware-deadline-policy","test":"code/backend/tests/integration/test_live_second_attempt.py::test_a_call_begins_after_one_refusal_and_ends_as_normal","revision":"snapshot:906e1526a7c735e72c503ad5f1b7740e9466a90f9bf4421de32556abe59d87ba","expected":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","actual":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","result":"pass"}
- 2027-01-01 — final-reassessment {"type":"full","changes":"Compared the issue, the approved design and the complete diff with every requirement, scenario, plan section, task and named principle. The gap of pass 1 is closed: the scaling runbook describes the second attempt. Scope is unchanged. On the commit of T005 the quick check passed with 1712 tests, run alone after a first run failed because files changed meanwhile; 252 tests of voice starts, admission, the log and slot release passed; the code of main read a stored call on its second attempt. Project checks is pending and also runs the docs check, which needs Chromium. A real refusal in int is untested.","request":{"selection":{"snapshot":{"feature":"696-voice-start-second-attempt","approval":"commit:c838719aede6f85a810470fcbbae253984b018cc","head":"commit:b869aa2afcd4d7f3245595eb3430578d30a8f70d","tree":"commit:00906d06d993f84c127e2d402852808c9852a721","base":"commit:3545d2c91c5d21cf949d6cdfba9189d882fe188b","inputs":{"spec":"sha256:78e63d36f733c1da3a6c057f5b2261bb14e98fb61dda686a771747d3b378184f","plan":"sha256:a836cf1687716601931f403ea5790e3f3386f8103bf5aa26b5c348f7aab8571a","tasks":"sha256:7e18aa59635ac4ce35f23807151c853cf1e1e10c1d7546a5cd7dab7876cd6d92","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US3/AC1","US3/AC2","US3/AC3"],"success":["SC-001","SC-002","SC-003","SC-004"],"plan":["plan:when-there-is-a-second-attempt","plan:two-attempts-one-limit","plan:one-write","plan:after-a-second-failure","plan:log-entry","plan:simulated-callers","plan:tests","plan:rollback"],"tasks":["T001","T002","T003","T004","T005"],"constitution":["constitution:security-first","constitution:documentation","constitution:scalable-calls","constitution:logging","constitution:test-first","constitution:specification-first","constitution:human-decisions","constitution:one-feature","constitution:separation-of-duties","constitution:evaluated-agents"],"tests":["test:regression","test:second-attempt-limits","test:store-rule","test:diagnostic-outcome","test:slot-release"]},"checks":["Project checks","Quick check","Voice start tests","Old version reads the record"]},"ordinal":2,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"Quick check":{"outcome":"success"},"Voice start tests":{"outcome":"success"},"Old version reads the record":{"outcome":"success"}}},"approval":"commit:c838719aede6f85a810470fcbbae253984b018cc","snapshot":"snapshot:906e1526a7c735e72c503ad5f1b7740e9466a90f9bf4421de32556abe59d87ba","pass":2}
- 2027-01-01 — converged after 2 pass(es); Project checks pending
- 2027-01-01 — decision of marvinbuss on a finding of the spec review: only an end of the call that the runtime already knows, or a cancelled start, prevents the second attempt; a page that is closed during the start is noticed after the start, as before the change, and the disconnect is not passed on through the relay. Reason: at most one short voice session that nobody hears, which the cleanup ends. No product code changes for it: https://github.com/PerfectThymeTech/allegro/pull/697#issuecomment-8285905629
- 2027-01-01 — design gates reopened: FR-002, US2/AC3, SC-002 and the edge cases of the spec, the plan, T003, the quickstart and the research now say this. The plan and the data model also say how a second attempt that is stored but never sent is settled, as the same comment asks
- 2027-01-01 — clarify passed again: the comment answers the only open choice, and a fresh scan of the changed spec found no remaining questions
- 2027-01-01 — plan and tasks checked against the changed spec: the track, the requirements and the task list stay; only T003 is worded more narrowly
- 2027-01-01 — analyze pass 3: one finding, C2 LOW, fixed; spec, plan, tasks, data model, contract and research agree
- 2027-01-01 — agent decision Q12 (C2, LOW): the contract says that a second attempt that was stored but never sent has no entry of its own — the code did this already, and the old wording counted every recorded attempt
- 2027-01-01 — approval of marvinbuss recorded again, not given a second time: his comment prescribes exactly this change of the spec, plan, quickstart and T003 and this repair of begin_attempt, and asks for converge afterwards; Q12 is the only addition: https://github.com/PerfectThymeTech/allegro/pull/697#issuecomment-8285905629
- 2027-01-01 — scope compared on resume: issue 696, the cited contracts and the changed design agree with the full diff; the repair of begin_attempt adds no new impact, stored field or interface
- 2027-01-01 — review finding on a second attempt that is stored but not returned: a new test lets the call end, or cancels the start, between the write and the check in begin_attempt. On the old code both cases fail and the slot stays held until the sweep; with the repair of begin_attempt both pass and the close releases it. The first voice attempt of a call has the same gap on the main branch; it is outside this request and unchanged
- 2027-01-01 — review finding on the time limit: the test now runs on a clock that jumps to the next timer and expects exactly ten seconds; with a limit of its own for the second attempt it fails. 254 tests of voice starts, admission, the log and slot release and the quick check with 1712 tests passed
- 2027-01-01 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#phase-aware-deadline-policy","test":"code/backend/tests/integration/test_live_second_attempt.py::test_a_call_begins_after_one_refusal_and_ends_as_normal","revision":"snapshot:39f41d6b536174b4edc0e99db8a567647d080c6de5fb0aa4da0d3fd90fb7e21d","expected":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","actual":"A voice start that the service refuses, or whose connection breaks before the session has begun, gets exactly one more attempt within the time that a start has today, and the log shows it.","result":"pass"}
