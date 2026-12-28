---
feature: 368-run-single-case
issue: 368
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
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 368-run-single-case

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

- 2026-12-27 — scope: spec records the issue; full scan of the issue, the spec and the code of #169 found two open decisions
- 2026-12-27 — agent decision (visual): a small test-icon button in each text case opens the existing conversation dialog, with target, state, answer, conversation and judges from top to bottom — the issue asks for it and gives no image
- 2026-12-27 — clarify round 1: 2 question(s) posted (P368-C1)
- 2026-12-27 — resumed: clarify round 1 answers arrived. Scope compared with issue #368, its linked authority and the diff: only feature artifacts and no approved design yet; the answers fill the two open points and change nothing else in scope
- 2026-12-27 — clarify round 1: 2 answered (Q1 A, Q2 A), 0 deferred. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted in https://github.com/PerfectThymeTech/allegro/pull/471#issuecomment-8133569577; not personal decisions of @marvinbuss
- 2026-12-27 — agent decision Q3 (FR-005, FR-012): single runs count for the limit of open runs that all runs share, and get no limit of their own beside one per person — the engine has this one limit today, and a second one would need its own rule
- 2026-12-27 — agent decision Q4 (FR-002, FR-011): Retry runs on the chosen target, which the button names; the choice stays while the dialog is open and starts with the draft each time it opens — the issue asks for the draft at the start, and right after an error it is still the same target
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 1 (a8d4172 with the first tasks.md): 4 findings, none CRITICAL or HIGH: A1 (MEDIUM) no task proves that every environment leaves the feature off (Constitution X); A2 (MEDIUM) two checks leave out ci.py check, which CI runs on every push; A3 (LOW) the data model had a state that FR-008 doesn't name; A4 (LOW) the plan didn't say when the page stops reading
- 2026-12-27 — agent decision Q5 (A1, A2, MEDIUM; A3, A4, LOW): correct each where it is: T003 compares the environments and T001 proves that nothing exists without the setting; every check includes ci.py check; an unreadable result is an Error; the page reads again only while the dialog is open — plain corrections that change no scope
- 2026-12-28 — analyze pass 2 at 78a6337: 0 findings. All requirements have a task, and #470 at d527b1e sends messages only for Quality runs, so it changes nothing here
- 2026-12-28 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-28 — approval question Q6 posted for the design at 78a6337, with the deferral of the security and privacy reviews to #273
- 2026-12-28 — approved for implementation: Q6 A for the spec, plan and tasks at 78a6337, with the agent decisions on the look, Q3, Q4 and Q5. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/471#issuecomment-8133978358 as principle XI allows since version 8.1.0; not a personal decision of his. The security review of runs with a single case on a draft and the privacy review of their stored conversations are deferred to issue 273 and stay due before the evaluation setting is switched on. This doesn't cover merging or switching anything on
- 2026-12-28 — the approval changes the order of the merges, not the scope: the branch of 470 at 35ec5fc, which contains main at 4b49b19, is merged now and once more before the last push
- 2026-12-28 — T001 scope: issue, approval 8133978358, approved design at 78a6337 and full diff compared; unchanged, all evidence items kept
- 2026-12-28 — T001 done: the tests of the task and ci.py check pass. The target of a run was moved first in its own commit with 29 unchanged tests of the Quality page green. One test in test_audit_privacy.py that starts the whole app fails on this machine with and without the change, because the generated frontend folder has no postcss.config.js; ci.py quick creates it and runs at the end
- 2026-12-28 — T002 scope: issue, approval 8133978358, approved design at 78a6337 and full diff compared; unchanged, all evidence items kept
- 2026-12-28 — T002: the button in the case row and the dialog; the state tests cover the targets, answers, refusals, late answers and roles; the keyboard journey passes in both themes at 1440 and 320 px; the files of T002 plus the shared caller journey: 87 passed, and 27 state tests
- 2026-12-28 — scope comparison before T003: the issue, the approved design at 78a6337 and the full diff agree; no new impact, so nothing reopens; only documentation and proof are left
- 2026-12-28 — T003, done so far: the documents are written, and the document check passed with every link and 155 diagrams; the tests of the quickstart passed, including the privacy test, which needed the frontend folder; no environment sets the evaluation storage, and this change touches neither code/infra nor .github; the branch of 470 is merged at 74e5c3c
- 2026-12-28 — T003, still open: ci.py check passed on the commit of T002, but its repeat after the documents and the merge was cut off by a time limit near the end, without a failure and without a result; ci.py quick was stopped during the backend tests at about 31 percent, without a failure, and its management tests at about 25 percent
- 2026-12-28 — paused after T002, with T003 open for its last checks: session time budget
- 2026-12-28 — resumed: T003, its last checks
- 2026-12-28 — T003 scope: issue, approval 8133978358, comment 8135342237, approved design at 78a6337 and full diff compared; unchanged, all evidence items kept
- 2026-12-28 — T003 done: the branch of 470 is merged at f829edd in place of main, as the maintainer asked; the tests of the quickstart: 325 passed, with the privacy test and the keyboard journey; ci.py check and ci.py quick exit 0, quick with 1804 backend tests and the management part, whose output the harness keeps to itself; the document check passed with every link and 155 diagrams; no environment sets the evaluation storage
- 2026-12-28 — implementation complete
- 2026-12-28 — converge pass 1 settled by the agent: the start button stands beside Close at the end of the dialog, as the approved page layout in the plan says; the visual decision of the spec lists it between the choice and the state, and the plan is more precise. No requirement depends on the place, so no gate reopens
