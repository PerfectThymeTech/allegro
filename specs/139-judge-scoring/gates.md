---
feature: 139-judge-scoring
issue: 139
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
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 139-judge-scoring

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

- 2026-12-27 — agent decision (visual): Try it card in a third column right of the editor, below it on narrow screens — it is what the issue's images show and what #131 Q1 left room for
- 2026-12-27 — agent decision (visual): one diagram, from a finished conversation to a stored result — scoring crosses two apps and two stores
- 2026-12-27 — clarify round 1: 5 question(s) posted (P139-C1)
- 2026-12-27 — resumed: clarify round 1 answers; scope compared with the issue, the approved design (none yet) and the diff (artifacts only): the issue is unchanged, the answer comment adds the two open points of #414
- 2026-12-27 — clarify round 1: Q1-Q5 decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/pull/418#issuecomment-8109673971), 0 deferred; no person answered them one by one
- 2026-12-27 — agent decision Q6: Correct handover counts the expected agent as reached when it took part at any point — the issue asks for reaching it, not for ending there
- 2026-12-27 — agent decision Q7: Correct handover fails when the tested revision has no expected agent — a missing specialist is what the rule should find
- 2026-12-27 — agent decision Q8: runs without remembered judges are not scored — no environment has any
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan and tasks written: 11 tasks; agent decision (visual): Try it as third column, one diagram — as in the spec
- 2026-12-27 — analyze pass 1 (scan of 430ffe7, F1-F8): 0 CRITICAL, 0 HIGH, 6 MEDIUM, 2 LOW; an independent agent read the design against the code; no fix changes the spec
- 2026-12-27 — agent decision Q9 (F1, MEDIUM): failedCallsFail is written only when it is off — a written default would make every older Tool use judge unreadable
- 2026-12-27 — agent decision Q10 (F2, F3, MEDIUM): tasks reordered to T001-T010, each new module is used in the push that adds it, route inventory and metric route ship with the endpoint — otherwise four pushes fail CI
- 2026-12-27 — agent decision Q11 (F4, MEDIUM): a shortened history also gives Error for Correct handover — the messages that number the turns are gone, and FR-004 says so
- 2026-12-27 — agent decision Q12 (F5, LOW): one server limit of 65 seconds for a whole try — nothing enforced SC-004
- 2026-12-27 — agent decision Q13 (F6, MEDIUM): score each conversation as soon as it has finished — int keeps text conversations for 1 day, not the 30 days that Q1 was asked with; Q1's answer still works, and the approval question names the difference
- 2026-12-27 — agent decision Q14 (F7, F8, LOW): rules always answer Pass or Fail, errors use the runtime's usual form — both follow what the code does today
- 2026-12-27 — plan changed by Q9-Q14: tasks, analyze and approval reopened, tasks rewritten to match
- 2026-12-27 — analyze pass 2 (F9): 0 CRITICAL, 0 HIGH, 0 MEDIUM, 1 LOW; all files, requirements, tasks and planned pushes checked again
- 2026-12-27 — agent decision Q15 (F9, LOW): the coverage table names only T006 for FR-011 — only the background task recovers missing results
- 2026-12-27 — analyze pass 3 (scan of 477474d): 0 findings; every artifact read again in full
- 2026-12-27 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-27 — approval question Q16 posted for the design at 477474d
- 2026-12-27 — approved for implementation by @marvinbuss: Q16 A for the design at 477474d with Q6 to Q15, decided by Copilot under the standing instruction and posted from this account (https://github.com/PerfectThymeTech/allegro/pull/418#issuecomment-8110283782), not a personal decision; security review of endpoint and permit and privacy review of reasons and conversation text deferred to #273; doesn't cover merging or switching on
- 2026-12-27 — resumed: T001; scope compared with the issue, the design at 477474d and the diff (artifacts only): unchanged; the approval also asks to correct the documented retention of 30 days (T006, documentation) and replaces the full test run by ci.py quick, the changed test files and the browser tests of the page
- 2026-12-27 — scope compared before T001: issue, approved design at 477474d and the diff agree, nothing changed in scope
- 2026-12-27 — T001 checked: test_judging, test_judge_vector and test_permit_vector pass, the older permit test is unchanged; ruff and mypy are clean
- 2026-12-27 — T002 checked: scope unchanged; the judge, text and route tests of the runtime pass, ruff and mypy are clean; the tests were written before the code but their first run was after it. The 400 of the provider counts as an unusable answer, because its content filter refuses that way
- 2026-12-27 — T003 checked: scope unchanged; both new unit tests failed before the code because the switch was missing and pass now with their files, and the 4 browser tests of the Judges page pass; ruff and mypy are clean
- 2026-12-27 — T004 checked: scope unchanged; the run and result tests pass and nothing is stored twice; the first run of the new files stopped because the result model was missing, so the test in the run file was not seen failing by itself; ruff and mypy are clean
- 2026-12-27 — T005 checked: scope unchanged; the vector, judging and live composition tests pass, 63 of 63; the tests failed first because the service was missing; the audience and the permit reach no log line; ruff and mypy are clean
- 2026-12-27 — quick at the T002 commit: 1718 backend tests passed and one failed, because the new permit check raised a code without a public mapping; it now raises the mapped code of the start permit, the answer of the judge endpoint is unchanged, and the test passes; the management part of that run did not start
- 2026-12-27 — T006: scope unchanged compared with the issue, the approved design and the diff; the background task scores finished conversations two at a time and marks a run as judged after its end; the check passes with 112 tests; the entrypoint test first failed also without this change because the generated web directory of this checkout was incomplete, and passes after the initialisation that ci.py does; the retention of text history in the configuration guide and the security document now says 1 day as Terraform sets it
- 2026-12-27 — T007 done. Scope compared with the issue, the approved design at 477474d and the full diff: unchanged. The five new tests failed first because the method did not exist, then on the behavior until it was written. test_judging.py, test_evaluation.py and test_live_composition.py pass with 104 tests; ruff, mypy and check_modules are clean. The refusal of the release gate switch moved into the shared check, so a try refuses what a save refuses.
- 2026-12-27 — T008 done, scope unchanged: the card Try it on the Judges page, for editors only. An answer is shown only while the judge, its text and the conversation are the ones it is about. A native select and plain buttons, reachable with the keyboard. Checked: 50 unit tests of the page state and 5 browser tests of the page pass, with axe and no overlap at 1440, 1180 and 320 px. ruff, mypy and check_modules are clean. The first two unit tests were written together with the code, so they were not seen failing for the missing behavior.
- 2026-12-27 — T009 done, scope unchanged: after a refused or unclear save the server compares content and author of the stored version, and the page gets only yes or no. The same change by two editors was first reported as saved for the second one (the new test failed for that reason) and now counts as changed in the meantime. The two browser journeys read back what a judge reads, where it applies and the allowed handovers after a reload. Checked: 115 tests pass in test_judges.py, test_judges_state.py and test_evaluation.py; ruff and mypy are clean. Quick checks: the backend part passed at 4c2e3da with 1719 tests (no backend code changed since), the management part at e84f4e5 (T008) with 3432.
- 2026-12-27 — scope compared before T010: issue 139, the approved design at 477474d and the full diff have the same scope, nothing reopens
- 2026-12-27 — T010 in progress: main merged as ceaee8e without conflicts. The complete check run then found two problems of this branch, unused lint directives in the judge vector and a marker constant named like a secret; both are fixed, and lint, format and secret detection pass on all changed files, the other checks had passed. A new test failed at random because a random correlation ID can contain the conversation ID c1; fixed with a longer ID, 12 repeats passed
- 2026-12-27 — T010 proof so far: the storage setting occurs nowhere in infrastructure or workflows; the start of the reviewed fingerprint without the setting equals main for both registries (93cc5fbeb3642c58 and 9fc323b79e8c9bc3); 51 backend and 247 management tests of the quickstart passed, the 5 browser tests of the page passed, and the management half of quick passed with 3442 tests. Commit 2c3941f of T009 lacks its Refs line, its content is complete
- 2026-12-27 — paused after T009: session time budget. T010 still needs the backend half of quick on the merged branch and one complete green check run, then the converge pass
- 2026-12-27 — resumed: T010, then the converge pass. Main merged as ed8286a, it brought only harness and documentation files. Scope compared: issue 139, the approved design at 477474d and the full diff are unchanged, nothing reopens
- 2026-12-27 — T010 found a gap against the plan: a judge or dataset version that can't be read kept scoring waiting for ever instead of giving Error refused. The new test in test_judging.py failed first with a time-out after 24 simulated hours. The store now tells a damaged document from an outage, scoring treats it like a missing one, and the test passes with the other 147 of the three files; types, lint, format and secret detection pass
