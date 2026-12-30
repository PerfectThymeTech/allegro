---
feature: 580-voice-clock-ahead
issue: 580
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 580-voice-clock-ahead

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

- 2026-12-30 — agent decision (visual): nothing visible changes, because only the handling of speech in the runtime and one log entry change
- 2026-12-30 — clarify scan: scope, roles, failure cases, logging, limits, privacy and wording checked against issue 580 and specs 551, 007 and 008; the issue settles every choice, so no question is open. The kept limit for the log, the kept log entry and one entry per case are in the spec for confirmation at approval
- 2026-12-30 — clarify passed after 0 rounds
- 2026-12-30 — analyze pass 1: no findings; every requirement has a task, SC-003 is checked in int after the next deployment, and no size limit is exceeded
- 2026-12-30 — analyze passed after 1 pass(es); waiting for approval
- 2026-12-30 — trial of the final design in a discarded copy: the regression test failed without the repair for the stated reason and passed with it, and 468 voice, timing and logging tests passed; no test or repair is committed
- 2026-12-30 — approval question Q1 posted for the design at 6983a2e9
- 2026-12-30 — approved for implementation by @marvinbuss
- 2026-12-30 — approval source: https://github.com/PerfectThymeTech/allegro/pull/589#issuecomment-8207375293 for the design at ccd3ff73, which has the same spec, plan and tasks as 6983a2e9; the visual decision is confirmed; the pull request stays a draft until a person has read the code
- 2026-12-30 — scope comparison before the tasks: issue, linked specs 551, 007 and 008, approved design and diff compared; design unchanged since ccd3ff73, no new impact
- 2026-12-30 — reproduction {"requirement":"specs/551-voice-request-check/spec.md#FR-001","test":"code/backend/tests/integration/test_voice_records.py::test_the_callers_words_count_when_the_voice_clock_is_far_ahead","revision":"snapshot:ff42355e75680a1431d1d8de06a462c4d18ec970b91eb15e05ad8d7d6d283f13","expected":"However far the voice service's clock is ahead, the caller's words count while caller audio was forwarded in the last 10 seconds: the active agent gets the request, the idle limit is renewed and speech in progress is interrupted.","actual":"The caller was asked to clarify the request instead of getting the answer of the agent, because the words did not count.","result":"fail"}
- 2026-12-30 — regression {"requirement":"specs/551-voice-request-check/spec.md#FR-001","test":"code/backend/tests/integration/test_voice_records.py::test_the_callers_words_count_when_the_voice_clock_is_far_ahead","revision":"snapshot:e9422823ebdd324ac649d1a0e005cc1ec275314108d104333b2920faf3353cd5","expected":"However far the voice service's clock is ahead, the caller's words count while caller audio was forwarded in the last 10 seconds: the active agent gets the request, the idle limit is renewed and speech in progress is interrupted.","actual":"However far the voice service's clock is ahead, the caller's words count while caller audio was forwarded in the last 10 seconds: the active agent gets the request, the idle limit is renewed and speech in progress is interrupted.","result":"pass"}
- 2026-12-30 — T002: the regression test passed 12 of 12 runs alone and 12 of 12 while other tests were running; the 186 tests of test_conversation.py and test_turn_timing.py and the quick check passed
- 2026-12-30 — scope comparison after T002: issue, approved design and diff compared; design unchanged since ccd3ff73, no new impact
- 2026-12-30 — T003: 528 tests of voice, conversation, answer delivery, logging and the voice endpoint passed on the code of 3bc9a054, and the regression test passed again. With the check of forwarded audio removed, both rows of the timing test failed, because the stray words opened a second turn; the change was undone. SC-003 is named in the pull request as the check in int after the next deployment
- 2026-12-30 — scope comparison before convergence: issue, comments, linked specs 551, 007 and 008, approved design and full diff compared; design unchanged since ccd3ff73, no new impact
- 2026-12-30 — implementation complete
- 2026-12-30 — convergence pass 1 not finished and not counted: all 34 keys of the spec, plan, tasks, constitution and tests were compared with the code of 3bc9a054 and no gap was found. Project checks were still running, with one browser test job open and no failure, see https://github.com/PerfectThymeTech/allegro/actions/runs/52665111545. The next session needs green Project checks for the pushed head, then repeats the comparison and records the final evidence
- 2026-12-30 — note for the review: no test found so far fails when the unchanged check that a transcript is newer than the last one is removed; the behavior itself is as specified
- 2026-12-30 — paused in converge after pass 0: session time budget
