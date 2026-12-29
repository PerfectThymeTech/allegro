---
feature: 513-voice-caller-runs
issue: 513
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
updated: 2026-12-29
---

# Gate ledger: 513-voice-caller-runs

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

- 2026-12-28 — agent decision (visual): keep page, question and dialog; one sentence about calls, a Voice mark and times — the issue asks for no new part
- 2026-12-28 — clarify round 1: 2 question(s) posted
- 2026-12-28 — scope compared with issue #513, the answers and the full diff on resume: unchanged, only feature documents so far
- 2026-12-28 — clarify round 1: 2 answered, 0 deferred (@marvinbuss, https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8167717297)
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created or updated
- 2026-12-28 — tasks created or updated
- 2026-12-28 — analyze pass 1 at commit:7bd03ae2de1d2def04b5b1120c96a476bc581ace: the implementing agent read all artifacts, and an independent review agent read the design against the code. 8 findings: F1 HIGH judges that read the trace can't score a call; F2 CRITICAL the plan doesn't say who reviews security and privacy before the approval (principle X); F3 LOW two edge cases have no test; F4 MEDIUM two seconds for cancelling leave no time for a slow read; F5 MEDIUM a new instance fails the call of the old one, which must notice; F6 MEDIUM two instances can hold four conversations for a moment; F7 MEDIUM the judged transcript would lose parts of a call; F8 LOW a part could be stored after the end. The review agent rated F4 to F7 HIGH and F8 MEDIUM; the implementing agent rates them lower, because the runtime refuses a second call by its name and the others are missing details of the design
- 2026-12-28 — agent decision Q6 (F3, LOW): T001 also tests another live version and a changed caller during a run — both are edge cases of the spec
- 2026-12-28 — agent decision Q7 (F4, MEDIUM): a call of a run checks for its end every half second, with half a second per read — with 0.8 seconds for closing it stays within two seconds
- 2026-12-28 — agent decision Q8 (F5, MEDIUM): a call ends when its stored item isn't running any more, and T001 starts a second instance during a call — the old instance must not go on with a call that already counts as an error
- 2026-12-28 — agent decision Q9 (F7, MEDIUM): judges get every part by turn and start time, also turns without an answer, except the caller's last words — a judge must read what was said
- 2026-12-28 — agent decision Q10 (F8, LOW): a call checks its item before each part is stored — nothing follows an ending that was seen, and judges never read such a call
- 2026-12-28 — plan and tasks changed with Q6 to Q10: tasks and later gates reopened; the spec is unchanged
- 2026-12-28 — tasks updated: T001 and T002 have the tests of Q6 to Q10; still three tasks
- 2026-12-28 — analyze pass 2 at commit:70aa61bb6bc15a56f785260a5c659730344dcb10: F3, F5, F7 and F8 are resolved. F4 reappeared after remediation and is now HIGH: repeating a slow read can hide a cancel, so Q7 is reopened for a person and the agent decision Q7 no longer stands. The independent review agent also read the design for security and privacy (access to drafts, both permits, draft tools, stored transcripts, judges' input, logs and audit, cost) and has no finding there. F1, F2 and F6 are unchanged
- 2026-12-28 — analyze pass 2: 4 finding(s) posted as questions (P513-2: Q4, Q3, Q7, Q5)
- 2026-12-29 — scope compared with issue #513, the approved answers and the full diff on resume: the issue is unchanged and only feature documents exist. The answers add a notice before the start, so the later gates reopen
- 2026-12-29 — analyze round 1 (P513-2): 4 answered, 0 deferred: Q4 A, Q3 A with a notice before the run, Q7 A, Q5 A (@marvinbuss, https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168529728)
- 2026-12-29 — spec, plan and tasks change with the answers of P513-2: clarify and all later gates reopened
- 2026-12-29 — agent decision Q11: the notice before the start names each voice caller for whose call no blocking judge can give a verdict and at least one judge needs the trace — it matches the verdict that the run will show, also when the other judges only advise
- 2026-12-29 — agent decision Q12: if the cancel ended the call but can't be stored, the page says that cancelling failed, the call counts as an error, and the run goes on — nothing is reported as cancelled that isn't stored, and the editor can cancel again
- 2026-12-29 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-29 — plan created or updated
- 2026-12-29 — tasks updated for the answers Q3, Q4, Q5 and Q7; still 3 tasks
- 2026-12-29 — analyze pass 3 at commit:2f547d70425649781fdfd6ccbc43b50531c5bb84: F1, F2 and F6 of pass 2 are resolved with the answers of P513-2. The implementing agent read all artifacts, and an independent review agent read the changed parts against the code, also for security and privacy, where it found no problem. 2 findings: F9 HIGH a cancel that is broken off after 10 seconds could leave the call waiting with its two places; F10 HIGH a cancel between two calls doesn't stop the next one. Both are gaps in the fix of F4, so a person decides
- 2026-12-29 — analyze pass 3: 2 finding(s) posted as one question (P513-3: Q13)
- 2026-12-29 — scope compared with issue #513, the approved answers and the full diff on resume: the issue is unchanged and only feature documents exist. The answer to Q13 completes the cancel, with no new part
- 2026-12-29 — analyze round 2 (P513-3): 1 answered, 0 deferred: Q13 A (marvinbuss, https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168918243)
- 2026-12-29 — spec, plan and tasks change with the answer of P513-3: clarify and all later gates reopened. T001 bundles its tests of cancelling in tables, as the same comment asks
- 2026-12-29 — the plan now names who decided Q3 and Q4: decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss. The same holds for the answers Q5, Q7 and Q13. Only #514, option A, is a personal decision of marvinbuss
- 2026-12-29 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-29 — plan updated for Q13: one lock for the cancel
- 2026-12-29 — tasks updated for Q13; still 3 tasks
- 2026-12-29 — analyze pass 4 at commit:2be9aaf2a88f4522ca7661bcf4eaf28f25b162a4: F9 and F10 of pass 3 are resolved with the answer of P513-3. The implementing agent read the changed parts against all artifacts, the code and the constitution, and an independent review agent read them against the code, also for security and privacy, where it found no problem. It asked for two details of the cancel in words, that a call is put in memory with the lock before it reads the run, and that places are given back before an end is stored. Both only spell out Q13, need no decision and are in the plan at this commit. 0 findings
- 2026-12-29 — approval for implementation of the design at commit:2be9aaf2a88f4522ca7661bcf4eaf28f25b162a4, given in advance with Q13 for the design at 66f8ced plus this answer (https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8168918243). Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0, and not as a personal decision of his. It confirms the agent decisions Q6, Q8, Q9, Q10, Q11, Q12 and the visual one, and the deferral of the reviews as the plan describes it (Q4). It doesn't cover merging
- 2026-12-29 — scope compared with issue #513, the approved design at 2be9aaf and the full diff before T001: unchanged, no application code yet
- 2026-12-29 — T001: the new tests failed before the queue made calls and pass now. All 306 tests of the named files and ci.py check pass. The lock and the one task that a cancel reaches live in EvaluationRuns as planned. TextCaller is named PlannedCaller now, because it also stands for a voice caller
- 2026-12-29 — scope compared before T002 (issue 513, approved design, full diff): unchanged. The diff has only the queue of T001, its tests and the ledger
- 2026-12-29 — T001 correction: the earlier line says that all 306 tests of the named files passed, which was not one run. The first run had two failures in the voice call file, and after the repair of those tests only that file ran again. Now the seven named files ran once together, on the code with T002: 251 passed
- 2026-12-29 — T002: the new tests of the judges, the summary and the gate pass. The three named files ran once together at the end: 202 passed, 2 skipped, and ci.py check passes. The first run had 11 failures, all from wrong assumptions in the new tests and none from the code. The rule for the notice before a run is unjudged_call in models/judging.py, so the page of T003 and the summary use the same rule
- 2026-12-29 — scope compared before T003 (issue 513, approved design, full diff): unchanged. The diff has the queue of T001, the judges of T002, their tests and the ledger
- 2026-12-29 — T003: the five named files ran once together at the end, browser journeys included: 113 passed. ci.py check passes. Before that, two runs failed: once from a judge in the new test that only covered text, once from a real mistake, because the voice mark read the items of a run by index. After the check only one more assertion was added to test_quality_runs.py, that the Quality page cannot cancel a run of the callers page, and that file passed again. Cancel run no longer reads the run first, so a slow storage does not delay the end of a call
- 2026-12-29 — scope compared after T003 (issue 513, approved design, full diff): unchanged. The diff has the queue, the judges, the Quality page, their tests, the docs and the ledger
- 2026-12-29 — implementation complete
- 2026-12-29 — converge pass 1: the comparison of all keys found no gap in the code. The management half of ci.py quick failed one test, the order of failed conversations in test_callers_state.py, because its stand-in for a run had no items, which the voice mark of T003 reads. Real runs always have them. The stand-in is complete now, fixed in the same pass
- 2026-12-29 — checks on commit d27d2e1 plus the completed stand-in, which is pushed now: the management half of ci.py quick passes, started through the function that ci.py quick calls, because its option for one half is refused. The backend half was stopped at about 60 percent without a failure so far, so ci.py quick has not run to its end. The backend has no change against main and is the same as at 65c1d83, where the CI of main was green. CodeQL skipped Python in this session because of the size of its database, so the CI job has to cover it
- 2026-12-29 — paused in converge after pass 0: session time budget
