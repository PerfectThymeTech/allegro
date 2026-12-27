---
feature: 372-judge-turn
issue: 372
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
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 372-judge-turn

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

- 2026-12-27 — specification created from issue #372
- 2026-12-27 — agent decision (visual): results are the last section of the turn, above Replay as text and Compare with, with the summary beside the heading, then the button and one row per judge — the issue's image shows this order
- 2026-12-27 — clarify round 1: 3 question(s) posted
- 2026-12-27 — resumed: answers to P372-1; scope compared with issue #372, the spec and the full diff: no code yet, access falls away because only editors can judge, everything else applies
- 2026-12-27 — clarify round 1: 3 answered, 0 deferred (P372-1 Q1: A, Q2: B, Q3: A) — decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from @marvinbuss's account, not his personal decisions: https://github.com/PerfectThymeTech/allegro/pull/462#issuecomment-8126757810
- 2026-12-27 — agent decision Q4: judges that read the trace end with an error when the turn has no complete timing, and the others are asked — a judge must not decide from a trace that lacks steps, and an error counts neither as passed nor as failed
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 1: 2 findings (U1 MEDIUM: no rule for the timing of a reply that is stopped before its first word; C1 LOW: judging an ended session and leaving the page had no test)
- 2026-12-27 — agent decision Q5 (U1, MEDIUM): timing without a turn waits for the reply's ID, and after a stop the turns that still wait get it in order — a stop never brings an ID, and the runtime answers messages in order
- 2026-12-27 — agent decision Q6 (C1, LOW): T003 also tests a turn of an ended session and leaving the page — the spec names both cases
- 2026-12-27 — analyze pass 1, independent agent reviewer: C2 (reviewer HIGH, agent MEDIUM: a judge that gives a score can't answer Unsure; #139 never offered that, and nothing is stored or decided from it) and U2 (event size; no finding, because live_audio_js.py caps the page's text at 262144 bytes)
- 2026-12-27 — agent decision Q7 (C2, MEDIUM): a judge that gives a score and reads the trace scores what it sees and says in its sentence what it couldn't check — it is asked and told as answered in Q1, and the answer format of #139 stays the same
- 2026-12-27 — spec changed by agent decision Q7: clarify, plan, tasks and analyze reopened
- 2026-12-27 — clarify passed again: fresh scan of the whole spec after Q7 found no remaining question
- 2026-12-27 — plan created or updated: contract and data model follow Q7
- 2026-12-27 — tasks created or updated: T002 covers both scales
- 2026-12-27 — analyze pass 2: full pass at a38c8605, 0 findings
- 2026-12-27 — approval question Q8 posted for the design at a38c8605
- 2026-12-27 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-27 — planned disabled increment (constitution X), not yet approved: the section needs the v2 shell (#297) and the evaluation setting (#273), both off everywhere, so merging activates nothing. Proof: the checks without the setting in quickstart.md. Undo: revert the pull request; nothing is stored. Deferred: the independent privacy and security review of judging a turn, due before the evaluation setting is first switched on, to be listed in #273. Owner: @marvinbuss
- 2026-12-27 — approved for implementation (Q8: A) at a38c8605, with the listed agent decisions and the deferral of the independent security and privacy reviews to #273, where they are listed — decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his: https://github.com/PerfectThymeTech/allegro/pull/462#issuecomment-8127964934
- 2026-12-27 — check of T004 as directed in the approval: ci.py check, the named test files and the browser tests of Test Lab, and ci.py quick once at the end; CI runs the whole test command
- 2026-12-27 — scope reassessed after merging main with #451: issue, approved design and full diff compared, no code yet, scope unchanged
- 2026-12-27 — T001 done: the five cases of timing before its reply pass; three failed before the change. The first full Test Lab run had one failure of 84, because timing without a waiting turn was kept; it is dropped now, and the 32 affected tests passed again. lab_audio_js.py needed no edit, because a reply that ends without text already passes on its ID. ci.py check passed
- 2026-12-27 — T002 done: the 40 tests of the two named files passed, and ci.py check passed. services/judging.py of the runtime needed no edit, because a request with the new field needs no trace
- 2026-12-27 — T003 scope compared with the issue, the approved design and the full diff: unchanged. Running judges are stopped when the page is left, the session changes or the role is lost, checked every second and at each result
- 2026-12-27 — T003 done: tests/integration/test_turn_judging.py has 16 passing cases with a stand-in for the runtime; the unchanged tests of runs and Try it and of the test session state pass
- 2026-12-27 — T004 scope compared with the issue, the approved design and the full diff: unchanged. The browser tests of Test Lab run with it; the whole test suite is left to CI, as decided with the approval
- 2026-12-27 — T004 done: without the section on the page the keyboard journey failed, with it the 3 browser tests passed; tests/integration/test_turn_judging.py 16 passed, browser tests test_test_lab.py and test_save_case.py 88 passed, ci.py check exit 0. The whole ci.py test is left to CI as the approval says
- 2026-12-27 — Merged main with #461 without a conflict; nothing here had to change. On the merged head ci.py check passed, the backend judging tests 40, the management integration and session state tests 57 and the browser tests test_turn_judging, test_test_lab and test_save_case 91
- 2026-12-27 — ci.py quick on the merged head failed: the backend part passed with 1802 tests, and in the management part test_test_route_shows_the_lab_only_in_v2 lacked the new load event and test_the_guard_accepts_every_registered_event_and_no_other lacked a sample for a list of lists. Both tests are completed without weakening them and pass now; the management part has to run again
- 2026-12-27 — The requirements, scenarios, plan and tasks were compared with the code and the docs by reading: no gap found. No converge pass is counted yet, because its checks have to pass on the final head. CodeQL was skipped in this session because its database was too large
- 2026-12-27 — paused after T004: session time budget. Next: ci.py quick, ci.py check, then the converge pass
