---
feature: 125-turn-timing-telemetry
issue: 125
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 5
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 125-turn-timing-telemetry

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Don't mark a gate as passed
on the human's behalf.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |
| `review_rounds` | Rounds of automated review triage on the pull request (decisions are in the PR's triage summary comments) |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-26 — clarify round 1: 5 question(s) posted (P125-C1)
- 2026-12-26 — spec changed by the answers to clarify round 1 (P125-C1 at 4af5ca0b); plan and later gates stay pending
- 2026-12-26 — clarify Q1 to Q5: A. Copilot decided them under @marvinbuss's [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted them [from his account](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8088887632); they aren't his personal decisions
- 2026-12-26 — clarify round 1: 5 answered, 0 deferred
- 2026-12-26 — agent decision Q6 (FR-004): voice events nest agents and tool calls inside the agents phase — #141 shows tool times for voice too, and the three main phases still add up
- 2026-12-26 — agent decision Q7 (FR-009): each tool call says completed or failed — #141 names failed calls and has no other source
- 2026-12-26 — agent decision Q8 (FR-007): an undelegated turn without a known end of sentence counts from the arrival of the caller's last words, marked estimated — it has no delegation to count from
- 2026-12-26 — agent decision Q9 (FR-008): a spoken request to clarify is an answer, the failure line isn't — the caller hears a reply in the first case and an apology in the second
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated. High-risk track (new public event about a conversation). Review deferral to #299 is only proposed; it needs an explicit decision at approval. Open point: the issue's caller-stops mapping is late by the recorded clock drift (research R5).
- 2026-12-26 — tasks created or updated: 12 tasks in 5 phases, tests first within each task.
- 2026-12-26 — analyze pass 1 at 1f41e46 plus the new tasks: F1 HIGH (caller-stops mapping is late, research R5), F2 MEDIUM, F3 LOW, F4 LOW. F1 needs a person (Q10).
- 2026-12-26 — agent decision Q11 (F2, MEDIUM): an oversized event drops tool calls, then handovers, never agents. The spec keeps agents, and they always fit.
- 2026-12-26 — agent decision Q12 (F3, LOW): a client lost after an undelegated answer gives a completed log entry and no event. The answer had started.
- 2026-12-26 — agent decision Q13 (F4, LOW): T003 and T005 state that handovers and limits follow in T008. Each push then says what its event holds.
- 2026-12-26 — analyze pass 2 at 7c5c55a: F1 HIGH still open, F5 LOW new. F2 to F4 are fixed. 16/16 FR and 6/6 SC map to 12 tasks.
- 2026-12-26 — agent decision Q14 (F5, LOW): caller words with neither an answer nor a delegation aren't a turn, so they get no log entry. The spec's assumption already says so.
- 2026-12-26 — analyze pass 3 at 33a0d197: only F1 HIGH is open. No new findings. Handover targets in the event are always configured agent ids, never text from the model.
- 2026-12-26 — asked Q10 (F1, HIGH) as P125-A3. The approval question follows separately once Q10 is settled.
- 2026-12-26 — Q10 (F1, HIGH): A, P125-A3 at 33a0d197. Copilot decided it under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not marvinbuss personally: https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8089402622
- 2026-12-26 — spec changed by Q10: caller stops comes from the voice service timeline and replaces the formula in the issue; a wait is never negative. Clarify and all later gates reopened. No approval existed.
- 2026-12-26 — agent decision Q15 (FR-005): late words of the same sentence belong to the turn in which they were spoken; only words that begin after the answer started count as speaking again — otherwise one sentence would give two turns
- 2026-12-26 — scope compared on resume: issue 125 and the recorded impacts are unchanged; Q10 changes only how caller stops is computed. High-risk evidence stays.
- 2026-12-26 — clarify passed after 1 round(s); fresh scan after Q10 and Q15 found no remaining questions
- 2026-12-26 — plan updated for Q10 and Q15: research R5 and R7, data model, contract, quickstart. The real-turn check of the timeline moves to #299.
- 2026-12-26 — tasks updated: T001, T005, T006 and T011 cover Q10 and Q15; still 12 tasks with the same ids.
- 2026-12-26 — analyze pass 4 at 8876d204: F1 is fixed by Q10. F6 LOW new: the timeline rule did not exclude transcripts that the runtime rejects. 16/16 FR and 6/6 SC map to 12 tasks.
- 2026-12-26 — agent decision Q16 (F6, LOW): only words that the runtime accepts as caller speech place the timeline — one stray position would shift every later wait
- 2026-12-26 — analyze pass 5 at 97bfc083: no findings. F6 is fixed. 16/16 FR and 6/6 SC map to 12 tasks.
- 2026-12-26 — analyze passed after 5 pass(es); waiting for approval
- 2026-12-26 — proposed deferral (Constitution X), effective only with the approval: independent security and privacy design reviews of the turn.timing event move to #299, before Console v2 is switched on. Rationale: the console asks for the event only in v2, which is off by default. Planned proof: T004, T007 and T012 show that nothing asks while v2 is absent, legacy, invalid or switched back, and that no environment file selects v2. Owners: the independent security and privacy owners review; the Test Lab page owner tracks both decisions in #299. Undo: select the legacy console. Not covered: the test.turn log entry, which starts with the next runtime deployment, and the reviews of this pull request.
- 2026-12-26 — asked Q17 (implementation approval) for the design at 97bfc083
- 2026-12-26 — approved for implementation: Q17 A for spec, plan and tasks at 97bfc083, with agent decisions Q6 to Q9 and Q11 to Q16 (https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8089635640). Copilot decided it under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted it from the account of marvinbuss; it isn't his personal decision. Not covered: merging, deploying or switching Console v2 on.
- 2026-12-26 — deferral in effect (Constitution X, disabled increment exception): the independent security and privacy design reviews of the turn.timing event are deferred to https://github.com/PerfectThymeTech/allegro/issues/299 and must be finished before Console v2 is first switched on. The check of the voice timeline in int belongs there too. Decided by Copilot under the same standing instruction (https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8089635640). Rationale, planned proof, owners and undo are in the proposed entry above. Not covered: the test.turn log entry and the reviews of this pull request.
- 2026-12-26 — scope compared before T001: issue 125, the approved design at 97bfc083 and the diff are unchanged in scope. main hasn't moved. The maintainer's comment asks for as many tasks as the session allows, so this session isn't limited to one phase.
- 2026-12-26 — implement session: T001 onwards
- 2026-12-26 — T001 passed: 45 tests in test_turn_timing and test_observability; without the change the collector tests failed on the missing module and the log test on unsafe_event_name; lint and types clean
- 2026-12-26 — T002 done: the optional setting turnTiming accepts true and false. Other keys, the name turn_timing, numbers, text and null are refused with settings_not_supported. The new test failed before the change. test_connection_contract.py passes
- 2026-12-26 — T003 done: a text turn with a tool call and a handover gives the agents, the tool call and the reply within 50 ms of the set delays, directly before text.completed. The new endpoint tests fail without the change. A failed turn and a lost client are logged as failed without an event, a greeting has no entry, and a client that did not ask gets the same messages as before. The runtime source of this task was already pushed in 3727110 under a wrong subject, because a stash and a push ran at the same time; this commit adds its tests
- 2026-12-26 — T004 done: a valid text timing reaches the browser unchanged before text.completed. Fifteen kinds of invalid timing are dropped and logged with the mode only while the conversation goes on, and planted words do not appear in any log entry. A composed console asks only with the v2 shell, not with the shell absent, legacy or switched back. 113 tests pass; 19 fail without the change
- 2026-12-26 — T005: a delegated voice turn runs from caller stops to the first audio of the answer and is sent with that audio. 6 new cases in test_turn_timing.py fail without the change and pass with it (12 passed in the file). A contract case for the message envelope and sequence passes. ruff and mypy are clean. The full voice contract file runs again with T006.
- 2026-12-26 — 38 tests of turn timing, voice session end and wait feedback pass. The full voice endpoint contract suite passes with 282 tests. On the source before this task the cases for a stopped test and the goodbye fail
- 2026-12-26 — The checks of the task pass with 162 tests in the console unit, timing and browser files, and 42 tests with the extended composition test. The composition test proves that text and voice ask for timing in v2 only. Six voice cases fail on the source before this task. Chromium was installed for the browser tests
- 2026-12-26 — T008: the two new handover and limit tests fail on the source of T007 and pass now; 343 tests of the affected files pass, mypy and ruff clean. The step limit is still 8. In a voice turn the clarity check counts as a step, as it already does toward the limit. Found on the way: T005 broke the paired load test, whose voice double has no turn timing; it passes on the source before T005. T005 evidence did not cover that file. Fixed with T010.
- 2026-12-26 — T009: words planted in the caller's question, a handover argument, the tool result, the prompts and the answer reach the model or the client, and none is in the timing event or the turn log entry, for a text turn and a voice turn; 31 tests of the file pass. The collector never receives these words, so there was no failing state before.
- 2026-12-26 — T010 and T011 are written but not ticked. The first run of the timing measurement passed with an added median p95 of -0.24 ms per text turn and -0.005 ms per caller frame. A later run of the whole load file, while Chromium rendered diagrams on the same machine, failed four latency limits: 6.0 ms for turn timing, and 7.3, 5.6 and 7.0 ms in the paired latency test for failed, recovering and overloaded. The single pairs vary from about -10 to 12 ms. Noise is likely but not proven, so the file needs a run on an idle machine. Two test doubles lacked the timing interface, one since T003 and one since T005; both are fixed
- 2026-12-26 — T010: on an idle machine the turn timing test and the five paired latency tests pass. Median added p95 over five pairs is -0.19 ms per text turn and -0.003 ms per caller frame, with limits of 3 and 0.1 ms. A voice turn adds 0.004 ms and an answer frame 0.017 ms at p95. The four failures logged before did not repeat, so they came from the load on the machine. The limits can fail on a busy machine
- 2026-12-26 — T011: verify_docs passes with 470 documents and 133 rendered diagrams. CodeQL reports no Python alerts
- 2026-12-26 — paused after T011: session time budget
- 2026-12-26 — resumed: T012, full checks (Phase 5)
- 2026-12-26 — scope comparison on resume: issue acceptance criteria, approved design at 97bfc083 and current artifacts agree. Since the approval tasks.md differs in ticks only. main has nothing new. No escalation
- 2026-12-26 — two gaps found while reading the finished change, both inside the approved scope. SC-001: the phase tests allowed 50 ms below and 200 ms above the set delays; they now run on a test clock and allow 50 ms either way. An added error of 100 ms in the measurement fails two of them, which the old tolerance would have let through. FR-016: the configuration guide still named the old ten-second budget and now names the current ones. 21 tests of the file and verify_docs pass
- 2026-12-26 — T012 open: on 119becf the full test command failed, 1979 backend tests passed and 1 failed; the overloaded case of test_paired_latency_and_caller_parity measured a median of 3.07 ms against the 3 ms limit of the existing load test; the check and frontend commands passed
- 2026-12-26 — T012 comparison: that latency case alone, eight alternating runs each; the base exceeded 3 ms once (4.35 ms), the branch never; median of the run medians 1.39 ms on the base and 1.60 ms on the branch; no clear regression, limit and test left unchanged
- 2026-12-26 — T012 inactivity: the environment files under code/infra/environments select no v2 shell
- 2026-12-26 — T012 management tests: not reached by the failed test command; a separate run was stopped unfinished after about ten minutes at the time limit and gives no result
- 2026-12-26 — paused after the first T012 run: session time budget; next session runs the full test command first and alone, it needs more than 14 minutes for the backend and then the management tests
- 2026-12-26 — resumed: T012 management tests, then the converge pass
- 2026-12-26 — scope comparison on resume: issue text and acceptance criteria unchanged; spec, plan, contracts, data model, research and constitution equal the design approved at 97bfc083; tasks.md differs in ticks only; main has nothing new and 371 is still open. No escalation
- 2026-12-26 — T012 management tests on 3120961: the first full run failed in one test, test_editing_with_the_keyboard_only in the studio browser tests, and passed all others; alone that test failed once in five runs. It is the known intermittent failure of issue 370, seen on main as well, and this feature changes no studio code. The second full run passed completely
- 2026-12-26 — T012 backend tests: the result on 119becf, 1979 passed and 1 failed, and the comparison with the base stand as the result by the direction in PR comment 8091547591; issue 369 tracks that latency test. The full test command as one run has therefore not passed. A further run on 3120961 next to the management tests gave 1979 passed and 1 failed, the delayed case of the same test with a median of 3.002 ms against 3 ms
- 2026-12-26 — T012 on 3120961: the check, frontend, e2e and docs commands passed; no environment file selects v2
- 2026-12-26 — implementation complete
