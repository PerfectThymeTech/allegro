---
feature: 749-parallel-simulated-calls
issue: 749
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
implement: in-progress
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2027-01-02
---

# Gate ledger: 749-parallel-simulated-calls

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

- 2027-01-02 — specified from issue 749; scope recorded as a new feature with data, interface and access impact
- 2027-01-02 — clarify round 1: 4 question(s) posted
- 2027-01-02 — clarify round 1: 4 answered, 0 deferred; answers by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/754#issuecomment-8305681130
- 2027-01-02 — resumed: compared the issue, the answers and the spec; no product code yet, scope unchanged
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan created or updated. A trial outside the repository counted 244 new lines of product code
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 1 found six findings, four MEDIUM and two LOW, and no CRITICAL or HIGH one
- 2027-01-02 — agent decision Q5 (F1, MEDIUM): T002 also corrects how many sounds wait in two documents — otherwise they would be wrong after the change
- 2027-01-02 — agent decision Q6 (F2, MEDIUM): the plan says about 170 MB instead of 90 MB for the sounds — the running calls and the request were left out
- 2027-01-02 — agent decision Q7 (F3, LOW): the research names the one existing test that has to change — it expects that three sounds wait
- 2027-01-02 — agent decision Q8 (F4, MEDIUM): every task names FR-017 — each one changes its own documentation
- 2027-01-02 — agent decision Q9 (F5, MEDIUM): T002 also tests two calls that end together and judges without a place — the spec names both cases
- 2027-01-02 — agent decision Q10 (F6, LOW): the plan says that int has no capacity target and that SC-001 is the measure — principle VI asks for it
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated, with the fixes of analyze pass 1
- 2027-01-02 — analyze passed after 2 pass(es); waiting for approval
- 2027-01-02 — approval and design review requested for the design at 1e74c076
- 2027-01-02 — approved for implementation by marvinbuss at the design 1e74c076, with Q5 to Q10 confirmed: https://github.com/PerfectThymeTech/allegro/pull/754#issuecomment-8306300080
- 2027-01-02 — the owner of the runtime accepted the design review of principle X in the same comment: the second identity may only open the side of a simulated caller. A separate agent checks this on the built code. Work stops for a question only above 320 new lines of product code
- 2027-01-02 — resumed: compared the issue, the approval and the design; no product code yet, scope unchanged; next T001
- 2027-01-02 — T001: scope compared with the issue and the approved design, unchanged. Before the code two tests failed for the named reasons: there was no list of identities, and the second identity was refused as unauthorized. After it all 58 tests of the file passed, the one with two connections ten times in a row, and the quick check passed with 1712 tests.
- 2027-01-02 — T002 done: a run holds as many calls at the same time as it stores, one or two, each with its own identities, sessions, sound and result. Without the changed services 18 tests failed: 17 because start got an unexpected argument at_once and one because only three sounds waited. The product code was written shortly before the tests, so this was shown by taking the services back. With them 325 tests of the six named files pass, and the 21 new cases of parallel calls passed ten times in a row while the docs check ran beside them. One finding was fixed on the way: two calls that found a full runtime would have ended each other's pauses, so a call that never connected wakes nobody. Scope compared with the issue, the approved plan and the diff: unchanged. 71 new lines of product code so far.
- 2027-01-02 — T002 quick check: the first run failed on one comment line of 101 characters in evaluation_talk.py and on the types hook, which only saw files being edited during the run. The line is shorter now and the whole quick check passes in a run without edits.
- 2027-01-02 — T003 is written but not ticked, because its docs check has not run yet. Scope compared with the issue, the approved design and the diff: unchanged. The tests came first and failed because the dialog had no such choice. Then the 151 unit and integration tests of the task passed. The browser test first failed at the recordings; the cause was the stand-in of the tests, which refused the number before its run had a purpose. After that fix all 3 browser cases passed, in both themes and at 320 px. The quick check passed with 1712 tests, 12 skipped. New product code so far: 147 lines of at most 320.
- 2027-01-02 — paused after T002: session time budget. Next: run the docs check, tick T003, then T005 and T004, then the independent check of the second identity that the maintainer asked for, then converge.
- 2027-01-02 — resumed: T003, its docs check. The issue, the approved design and the diff are unchanged in scope. The branch merges with main without conflict and the rules of the agents are the same, so main is not merged.
- 2027-01-02 — T003 done: the docs check passes with all diagrams, after the browser was prepared in this new environment. The tests and the quick check had passed in the session before. Scope compared: the issue, the approval and the approved design are unchanged, and the task changes only the dialog and its documentation.
- 2027-01-02 — T005 done: the result says how many calls were held at the same time, and times of runs with different numbers stand there with their number and without a difference. The tests came first and failed. Then the 381 tests of the touched management files, the browser tests of Quality and of the times, the docs check with all 177 diagrams and the quick check passed. The stored number is read from the details of a run instead of its summary; that is only another place than planned. Scope compared with the issue, the approval and the design: unchanged.
- 2027-01-02 — T004 done: while conversations run, the runtime writes one line every 30 seconds with their number, processor time, memory and the longest delay of its event loop. The tests came first and failed, because the module was missing and the event was refused. Now the touched backend test files pass. The tests that depend on time passed 10 times in a row, and before the last change of the tests also 6 times on a busy machine. The docs check and the quick check pass. A wider run of 16 backend files was cut off by my own time limit at 37 percent without a failure, so the full backend suite is left to Project checks. The feature has 279 new lines of product code, and the limit is 320. Scope compared with the issue, the approval and the design: unchanged.
- 2027-01-02 — implementation complete: all five tasks are built, and the scope compared with the issue, the approval, the design and the whole diff is unchanged.
- 2027-01-02 — Check of the second technical identity by an agent that did not write the code, as the maintainer asked with Q11. Result: the second identity may do exactly what the first one may. Both pass the same signed permit, hash of the caller and workload identity, each permit works once, and the judge, listening and speech refuse both. But one finding of low severity is open: the addresses for the voice and text conversations of people do not refuse the two technical names themselves. They refuse a voice permit with the hash of a caller, and only the management app makes sure that the names always come with that hash. Using the gap needs the signing key and the workload identity of the management app. It is older than this feature and holds for the first identity too. I read the two places in the code and they are as the agent says.
- 2027-01-02 — FR-009 is not fully met because of that finding, so converge stops for Q12 before its first pass. No pass is counted. The repair would be a few lines in voice.py and text.py of the runtime with tests, within the limit of 320 lines.
- 2027-01-02 — resumed: Q12 answered with B by marvinbuss in a comment on the pull request, as original decision of a person. The runtime refuses both identities for the voice and text conversations of people, with one check for both places if possible, and the limit of 320 lines stays. Compared with the issue, FR-009, the approval and the diff: this is work that FR-009 already asks for, so the scope is unchanged and no gate reopens. It becomes T006. The branch merges with main without conflict, and the rules of the agents are the same, so main is not merged.
- 2027-01-02 — T006 done: one check beside the check of the permit now serves both addresses for conversations with an agent, voice and text. It refuses both technical identities, with or without the hash of a caller, as permit_invalid. The tests came first: 12 failed, because the voice address answered ready and the text address answered 200. After the change the same selection passed. Of the 942 tests in the five touched backend files, a first run was cut off by my own time limit at about 70 percent without a failure, and a second run of the remaining 322 passed. The quick check with 1712 tests and the docs check with all 177 diagrams pass. The feature has 294 new lines of product code, and the limit is 320.
- 2027-01-02 — Second check of the identities on the built code, again by an agent that did not write it and only read it: no findings. Only three addresses take a permit for a start. Voice and text refuse both names, and the side of a simulated caller needs one of the two names and the matching hash. Nothing treats the two names differently, and each permit works once. The agent ran no tests, and it notes that the new tests do not check recordings, nor the places for text. The order in the code shows that the refusal comes first.
- 2027-01-02 — Scope compared again with the issue, the approval, the approved design and the whole diff: unchanged. The contract for the identities says that the other addresses do not change. The answer to Q12 goes beyond this one sentence on purpose, and FR-009 already asks for it, so the approved contract stays as it is.
