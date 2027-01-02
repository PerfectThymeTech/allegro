---
feature: 709-slow-state-read
issue: 709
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
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2027-01-02
phase: converge
---

# Gate ledger: 709-slow-state-read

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

- 2027-01-02 — scope check at specify: issue 709, the contract of feature 002 and the code agree. Impacts are changed intent, the log interface and security. One failed read ends the call today also in an agent's own check, so this became a question
- 2027-01-02 — clarify round 1: 3 question(s) posted
- 2027-01-02 — clarify round 1: 3 answered, 0 deferred. marvinbuss chose A for Q1, Q2 and Q3 in https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295132104
- 2027-01-02 — agent decision Q4: every failed read that was not slow counts as refused by the store, also a broken connection or an unreadable answer. The issue names only two causes of the store, and the scope stays the same
- 2027-01-02 — scope comparison on resume: issue 709 is unchanged, the answers stay within it, and no code has changed. High-risk stays
- 2027-01-02 — clarify passed: a fresh scan after round 1 left nothing to ask
- 2027-01-02 — plan created after a trial in a scratch copy outside the repository, with no code in this branch
- 2027-01-02 — tasks created, five tasks, the first one reproduces the failure
- 2027-01-02 — analyze pass 1: nine findings from an independent check of the design and of the trial. F3 and F4 are HIGH and go to a person. F1, F2, F5, F6, F7, F8 and F9 are MEDIUM
- 2027-01-02 — F1 and F2 were reported as HIGH. They are MEDIUM, because the plan already asked for the newest state and for an end at the first success. Only the trial broke this, and the plan left the detail open
- 2027-01-02 — agent decision Q5 (F1, MEDIUM): overlapping reads are ordered by their start, and every check uses the newest confirmed state. Two states can have the same time stamp, so a refusal could be lost
- 2027-01-02 — agent decision Q6 (F2, MEDIUM): a successful whole check of any part of the call ends the repeat. The requirement counts the time without any successful check
- 2027-01-02 — agent decision Q7 (F5 and F6, MEDIUM): the line is written exactly once, also if the repeat is cancelled before it starts, and the ID of the call is read when the repeat begins. Otherwise a disturbance could leave no line or one without an ID
- 2027-01-02 — agent decision Q8 (F7, MEDIUM): plan and contract say that the browser gets another existing reason when a voice call ends this way. The issue asks for this reason, and the documents denied the change
- 2027-01-02 — agent decision Q9 (F8, MEDIUM): an interruption during a disturbance has the same effect as at any other time. The spec promised that sound already on its way is dropped, which does not happen today either
- 2027-01-02 — agent decision Q10 (F9, MEDIUM): the test of the 5 seconds covers all three kinds of calls, and the log is checked for the refusals too. SC-004 asks for both
- 2027-01-02 — design reset: the spec changed in one edge case and one impact fact, so clarify, plan, tasks and analyze were reopened
- 2027-01-02 — scope comparison: the issue, the three answers and the impacts are unchanged, no code has changed, and high-risk stays
- 2027-01-02 — clarify passed: a fresh scan of the changed spec left nothing to ask. Plan and tasks follow the change
- 2027-01-02 — trial: the 42 trial tests pass with the corrected order of reads. In the longer run of existing tests a second test needs a change, because its store outage of 4 seconds no longer ends the call. Plan and T002 name it
- 2027-01-02 — analyze round 1 published as S709B with Q11 (F3) and Q12 (F4). The decision script matched both open findings. Waiting for a person
- 2027-01-02 — analyze round 1: 2 answered, 0 deferred. marvinbuss chose A for Q11 and Q12 in https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295871524
- 2027-01-02 — design change asked for by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8295871524 because of issue 596: the check before a tool and before a model request uses a state that is less than half a second old, if the call has no repeat. Otherwise it waits for a check that succeeds. A healthy call reads the store no more often than today
- 2027-01-02 — design reset: the spec changed in FR-002, FR-006, one edge case and SC-005, so clarify, plan, tasks and analyze were reopened
- 2027-01-02 — scope comparison on resume: issue 709 and the first three answers are unchanged, the new rule stays within the scope, and no code has changed. High-risk stays
- 2027-01-02 — clarify passed: a fresh scan of the changed spec left nothing to ask. Plan, contract, data model, research and tasks follow the two answers and the rule for a fresh state
- 2027-01-02 — an independent check of this draft found two wrong statements, corrected before the commit. By the wording, a check that took 0.6 seconds was already too old when it succeeded, and the request of marvinbuss says that a confirmed check is enough. The limit of 16 seconds for a silent store did not hold for a quiet text conversation
- 2027-01-02 — analyze pass 2: one finding from an independent check of the design. F10 is HIGH and comes back after agent decision Q5, because a late answer with a final refusal would be ignored. 1 finding(s) posted as questions in round 2, S709C with Q13. The decision script matched it. Waiting for a person
- 2027-01-02 — analyze round 2: 1 answered, 0 deferred. marvinbuss chose A for Q13 in https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8296216055
- 2027-01-02 — design reset: the spec changed in one clarification and one edge case, so clarify, plan, tasks and analyze were reopened
- 2027-01-02 — simplification asked for by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8296216055, checked against the code: only the own writes of the runtime change a running slot without ending its call. So the order of reads is irrelevant for whether a call may go on, for a final refusal and for values that change. One rule for own writes stays. This replaces agent decision Q5
- 2027-01-02 — a simulation of this rule, not of the code, ran 60000 random sequences. No call fell back to an older state or got a wrong refusal, and leaving out any part of the rule made calls fall back
- 2027-01-02 — scope comparison on resume: issue 709 and all earlier answers are unchanged, the simplification stays within the scope, and no code has changed. High-risk stays
- 2027-01-02 — clarify passed: a fresh scan of the changed spec left nothing to ask. Plan, contract, data model, research and tasks follow the answer and the simpler rule
- 2027-01-02 — analyze pass 3: three findings from the independent check of the corrected design at commit 98be510, none of them HIGH. F11 is MEDIUM, F12 and F13 are LOW. marvinbuss allowed the agent to settle such points in https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8296216055
- 2027-01-02 — agent decision Q14 (F11, MEDIUM): a read that began during an own write may be used again until the next own write begins or ends, as the code does today. Otherwise a healthy call would read more often during a long write, which FR-006 forbids
- 2027-01-02 — agent decision Q15 (F13, LOW): T003 also tests that a released or fenced slot ends a text conversation with a silent model while a check is repeated. Only the stop and the 5 seconds had a test there
- 2027-01-02 — F12 (LOW) corrected: the list of decisions still showed Q5 as valid, although Q13 and the simpler rule replaced it. The approval question leaves it out
- 2027-01-02 — a second simulation, again of the rule and not of the code, compared the reads with the rule of today in 60000 random sequences. The plan before Q14 needed more reads in many of them. With Q14 none did, and no call fell back to an older state
- 2027-01-02 — design reset: plan, contract, data model, research and T003 changed after pass 3, the spec did not. Tasks and analyze were reopened. Issue, answers, scope and impacts are unchanged, no code has changed, and high-risk stays
- 2027-01-02 — analyze passed after 3 pass(es); waiting for approval. All three findings are settled. The agent reread the corrections itself, and no further independent check followed, because marvinbuss asked for only one. Q16 asks for the approval of the design at commit 1b4c4f5c
- 2027-01-02 — approved for implementation by @marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8296511687 at design commit 1b4c4f5c, also as the owner of the runtime and its security. He asked to run only the test files that the change touches, to search all tests for stand-ins of the checks before the last push, and to stop and ask if the fresh state, Q12, Q13 or Q14 needs more than the plan says
- 2027-01-02 — scope comparison before implementation: issue 709, the answers, the approved design and the impacts are unchanged, and no code has changed. High-risk stays
- 2027-01-02 — reproduction {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#service-boundary-and-admission","test":"code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer","revision":"snapshot:3c0ac4c23e1e83ba1d9840aaf1cad50e4cd7c301fb20ba2d2aa22374185d3779","expected":"A slow or failed read of the stored state doesn't end a running call. The call ends only when no check has succeeded for 5 seconds, or at once after a confirmed refusal, and the log names the cause.","actual":"All four calls end with upstream_unavailable after the third piece of sound, before all 20 pieces have arrived.","result":"fail"}
- 2027-01-02 — reproduction {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#service-boundary-and-admission","test":"code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer","revision":"snapshot:9010ca6bbcf15cb3fa974e6ec1e5b00ddf74113d4b1eb757c615628d2475fecd","expected":"A slow or failed read of the stored state doesn't end a running call. The call ends only when no check has succeeded for 5 seconds, or at once after a confirmed refusal, and the log names the cause.","actual":"All four calls end with upstream_unavailable before all 20 pieces of sound have arrived.","result":"fail"}
- 2027-01-02 — The reproduction ran again on the code from before the fix, because T002 extends its test file and the record counts only for the same file. So the new cases of T002 are committed right before the fix instead of with it, and both are pushed together.
- 2027-01-02 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#service-boundary-and-admission","test":"code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer","revision":"snapshot:d9d939e31d11bd7cc15bd09f52db8e7e28eee1edba3b2d9e3ca0d1ce52ba4e6a","expected":"A slow or failed read of the stored state doesn't end a running call. The call ends only when no check has succeeded for 5 seconds, or at once after a confirmed refusal, and the log names the cause.","actual":"A slow or failed read of the stored state doesn't end a running call. The call ends only when no check has succeeded for 5 seconds, or at once after a confirmed refusal, and the log names the cause.","result":"pass"}
- 2027-01-02 — T002 done. Two cases in test_admission.py now let half a second pass before the check, because the state of an own write counts as fresh since this change. The watcher case waits up to 6 seconds and the outage in test_slot_release_failures.py lasts 9 seconds, so that they outlast the 5 seconds. Their assertions are unchanged.
- 2027-01-02 — Checks of T002 on this runner: the new file passed 10 of 10 runs, 5 at a time; 522 cases of test_voice_endpoint.py passed in six parallel parts; the files for admission, conversation, text endpoint, slot release, simulated caller and workload identity passed. After these runs only a type annotation changed, and four text cases and all type checks passed again.
- 2027-01-02 — The record of the regression repeats the whole expected behavior, as its format demands. The part that the log names the cause is not built yet: that is T004.
- 2027-01-02 — To keep the reproduction valid, the cases of T003 and T004 for running calls go into a second test file next to test_slow_state_read.py that uses its helpers. Only the place differs from the tasks.
- 2027-01-02 — paused after T002: session time budget
- 2027-01-02 — resumed: T003. Scope comparison: the text of the issue, the approved spec, plan and contracts and the whole diff against main are unchanged in scope since the approval, so no gate reopens. main has nothing that this branch needs.
- 2027-01-02 — T003: the limits are proven by 45 new unit cases and 8 call cases, without a change of the product code. The call cases passed 20 whole runs and the case of a released slot 100 more, all with 20 runs at the same time. Failures on the way came from the test helper, which changed an outdated copy of the stored document under load. Of eight faults put into a copy of the code on purpose the unit cases found seven. The whole file for admission and the quick check passed.
- 2027-01-02 — T003: the eighth fault was the rule that lets work keep its own reason when it ends the call itself. Neither the older tests nor a new case with a failure of the model noticed it, so this rule isn't proven by a test. The new case itself shows the same error with and without a disturbance.
- 2027-01-02 — T004 done: the log entry test.check names the cause of each disturbance and how it ended. The 18 call cases for it passed in 10 parallel runs, all 28 cases of the limits file, 189 of test_admission.py and 36 of test_observability.py passed, and so did the quick check. The alert for dependency failures does not count the new entry. The command for the documents follows with T005. The search for stand-ins found one load test, test_staggered_two_replica_pressure with overload, whose stand-in of a call does not know the new check yet; it is repaired next.
- 2027-01-02 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#service-boundary-and-admission","test":"code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer","revision":"snapshot:6243f7ed1243583ab2c9c9e39408f74bf3346f33f32a773fe73a996212a06b88","expected":"A slow or failed read of the stored state doesn't end a running call. The call ends only when no check has succeeded for 5 seconds, or at once after a confirmed refusal, and the log names the cause.","actual":"A slow or failed read of the stored state doesn't end a running call. The call ends only when no check has succeeded for 5 seconds, or at once after a confirmed refusal, and the log names the cause.","result":"pass"}
- 2027-01-02 — T005 done: the architecture, the scaling runbook and the conversation endpoints describe the new rule, and the command for the documents passed. docs/security.md does not mention the check or its end, so it stays as it is. The load test test_staggered_two_replica_pressure failed since T002 because its stand-in of a text call lacked the new call; it has it now, its assertions are unchanged, and both overload cases pass. The tick and the ledger line of T004 are in this commit, because the push of T004 ran before they were written.
- 2027-01-02 — paused before converge pass 1: session time budget. Converge needs the full run of Project checks on this commit.
- 2027-01-02 — resumed: marvinbuss stopped the work before converge and replaced the design with a smaller one in https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8298159838
- 2027-01-02 — design reset: his five points change approved requirements. Q11, Q12 and Q13, agent decisions Q6 and Q14 and the check before a tool no longer apply, and the 5 seconds count from the last success. So clarify and every later gate are reopened, and the approval of 1b4c4f5c no longer counts
- 2027-01-02 — as he asked, all code, tests and documents outside this directory are back at the state of main. The former solution stays in the history at 3b516733
- 2027-01-02 — clarify passed after the smaller design: marvinbuss decided its five points in https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8298159838, and a fresh scan found no remaining questions. Q1, Q2 and Q4 still count. Q3, Q5, Q6, Q8, Q9 and Q11 to Q15 and the rule for a fresh state are replaced or dropped. Of Q7 and Q10 the one log line and the tests for voice and the simulated caller stay
- 2027-01-02 — plan, tasks, contracts, data model, research and quickstart are rewritten for the smaller design. T001 to T005 are new tasks with reused numbers and not started. Earlier entries about them, their reproduction and their regression belong to the former design at 3b516733
- 2027-01-02 — analyze pass 4 with an independent check of the documents and the trial: nothing CRITICAL. F14 HIGH, a repeat in the work of an agent could last longer than 5 seconds. F15 HIGH, a call that the runtime had stopped still waited for a read. F16 MEDIUM, the first disturbance could end without its log line. All three were faults of the trial against what marvinbuss had decided, so there was no choice to ask about. They are fixed in the trial with tests
- 2027-01-02 — analyze pass 4, agent decisions: F17 MEDIUM, the contract now names the read in perform. F18 MEDIUM, T003 now names the limits of sound and output. F19 MEDIUM, found by the agent itself, a write that overlapped another own write is not kept, because otherwise a late answer brought back an older state
- 2027-01-02 — analyze passed after 4 passes; waiting for approval of the smaller design at 53562259 with Q17. In the trial all 1005 tests of calls passed, and 201 of 204 in the smaller files; the other three need the new setup that the plan names. Nobody has checked the corrections after the independent check again
- 2027-01-02 — approved for implementation by @marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/710#issuecomment-8302322094 at design commit 53562259, also as the owner of the runtime and its security, with the agent decisions D1 to D4. He asked to stop and ask if admission.py grows by clearly more than the 82 lines of the trial
- 2027-01-02 — scope comparison before implementation: issue 709, his comments, the approved spec, plan, tasks and contracts and the impacts are unchanged since 53562259, and the branch has no code yet. High-risk stays
- 2027-01-02 — reproduction {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#service-boundary-and-admission","test":"code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer","revision":"snapshot:f9d1698b0b5fa956bd65332e15a7bfde86ce151fe6f1e1fbec0faacf69b981e4","expected":"A slow or failed read of the stored state doesn't end a running call. The call ends only when its last successful check is 5 seconds ago, or at once after a confirmed refusal, and the log names the cause.","actual":"All four calls end with upstream_unavailable before all 20 pieces of sound have arrived.","result":"fail"}
- 2027-01-02 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#service-boundary-and-admission","test":"code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer","revision":"snapshot:895d86c63c8a3dc88c20c0ab7966f34da5894aae52b8c735a00a0242b822ac67","expected":"A slow or failed read of the stored state doesn't end a running call. The call ends only when its last successful check is 5 seconds ago, or at once after a confirmed refusal, and the log names the cause.","actual":"A slow or failed read of the stored state doesn't end a running call. The call ends only when its last successful check is 5 seconds ago, or at once after a confirmed refusal, and the log names the cause.","result":"pass"}
- 2027-01-02 — T002 done: all four cases of the reproduction pass after the fix, and the files named in T002 pass. admission.py grows by 53 lines so far, below the 82 of the trial. The four existing tests have the setup that the plan names, and their assertions are unchanged.
- 2027-01-02 — T003 done: 16 call tests and 6 unit cases prove the limits, and none found a fault in the code of T002. The voice, text, slot release and reproduction files passed together (807 tests), and the quick check passed. Without the counter of own writes and without the half-second pause for sound, the new tests fail. The call tests are in tests/integration/test_slow_state_read_limits.py instead of the file that the task names, because the proof of the fault only counts while its own file stays unchanged.
- 2027-01-02 — T004 done: the check once per second writes one test.check line for each disturbance, with cause, duration and outcome. Its tests failed before the code and pass now. Three parallel runs of the two call test files and both unit files passed (240 tests each), and the quick check passed. A call that ends while its first slow read is still unanswered, before the limit of 0.9 seconds, has no line, because nobody knows yet whether that read is bad. admission.py grows by 70 lines net, 123 new and 53 removed, below the 82 of the trial. The call tests are again in the second test file.
- 2027-01-02 — T005 done: the architecture, the conversation endpoints, the monitoring and the scaling runbook describe the new rule, also the limits for text conversations. Every title and local link in the documents is valid. Chromium is not installed here, so Project checks renders the diagrams, and none of them changed.
- 2027-01-02 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#service-boundary-and-admission","test":"code/backend/tests/integration/test_slow_state_read.py::test_one_bad_check_leaves_the_whole_answer","revision":"snapshot:fa404e8876a29b1c6147a2d381d4a1f6b1abdfd8b27a85140f26421a33e7d487","expected":"A slow or failed read of the stored state doesn't end a running call. The call ends only when its last successful check is 5 seconds ago, or at once after a confirmed refusal, and the log names the cause.","actual":"A slow or failed read of the stored state doesn't end a running call. The call ends only when its last successful check is 5 seconds ago, or at once after a confirmed refusal, and the log names the cause.","result":"pass"}
- 2027-01-02 — scope compared after T005: the issue, the approved design at 53562259 and the full diff agree. Only the five named source files, their tests and the four documents changed. Nothing was added to or dropped from the approved scope.
- 2027-01-02 — implementation complete
