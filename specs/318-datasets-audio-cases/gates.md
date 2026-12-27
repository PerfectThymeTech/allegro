---
feature: 318-datasets-audio-cases
issue: 318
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
converge_passes: 1
converge_gap_passes: 1
updated: 2026-12-27
---

# Gate ledger: 318-datasets-audio-cases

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

- 2026-12-27 — agent decision (visual): play button at the right edge of the closed case row, duration beside the case name, clip before transcript in the form — matches the existing rows and lets people play without opening a case
- 2026-12-27 — clarify round 1: 3 question(s) posted (P318C1)
- 2026-12-27 — resumed: scope compared with issue #318, #176, the answers on the pull request and the full diff; unchanged, only feature artifacts exist and no design is approved yet
- 2026-12-27 — clarify round 1: 3 answered, 0 deferred (P318C1, https://github.com/PerfectThymeTech/allegro/pull/441#issuecomment-8116709307; decided by Copilot under the standing instruction in #176, not personally by @marvinbuss)
- 2026-12-27 — plan input from the same comment, decided the same way: case plus reference to a clip; reuse playback, container and stores; no new container, setting, role, dependency or permission; upload through the app in parts; clip first, then version; clean-up asks the versions right before it deletes; import message first; four tasks; one approval question that also defers the reviews to #273
- 2026-12-27 — agent decision Q4: CALLER_EVALUATION_STORAGE may name the storage account in place of enabled; enabled keeps datasets without audio; no new setting. Reason: nothing in the app knows the account address today. Shown in the approval question
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 1, A1 MEDIUM (agent decision Q5): a bare account name as the setting's value would also accept disabled or true; the value is the full storage address instead, and a test covers the typos
- 2026-12-27 — analyze pass 1 at ea16bbb, with an independent read-only review: 0 CRITICAL; findings A1 to A6 are fixed below. The review rated A2 and A3 HIGH; rated MEDIUM here, because A2 concerns only made-up clips of the last day after an operator switches audio off, and A3 needs a lost answer of the storage. The approval question names both
- 2026-12-27 — agent decision Q6 (A2, MEDIUM): after audio is switched off or the change is reverted, the operator deletes unused clips within the same 24 hours with steps in the runbook — the app can't reach the storage then, and the 24 hours of FR-008 stay
- 2026-12-27 — agent decision Q7 (A3, MEDIUM): the page's state on the server keeps the whole clip reference, read from the storage by id — otherwise the check after a lost answer reports a conflict that isn't one, and a second save could add the case twice
- 2026-12-27 — agent decision Q8 (A4, MEDIUM): each turn of a refused import line is checked on its own — saving stops at the first kind of mistake, so an empty turn would hide a secret in another one
- 2026-12-27 — analyze pass 1, wording: A5 (MEDIUM) FR-007 now separates a missing setting (Datasets off, as today) from enabled (no audio); A6 (MEDIUM) a clip whose storage answer was lost is unused and the clean-up deletes it, with a test
- 2026-12-27 — spec changed by A2, A3, A5 and A6; clarify, plan and tasks reopened for a rescan
- 2026-12-27 — clarify passed again after the spec change of pass 1; fresh scan of all categories found no remaining questions
- 2026-12-27 — plan and tasks checked again against the changed spec; both already contain the fixes of pass 1
- 2026-12-27 — analyze pass 2 at 46fb9c5, complete, with the same independent review: A1 to A6 are fixed, no new finding; 12 of 12 requirements have a task, 4 tasks in 4 phases, no size limit exceeded
- 2026-12-27 — analyze passed after 2 pass(es); waiting for approval (Q9), which also asks to defer the independent security and privacy reviews to #273
- 2026-12-27 — approved for implementation at design revision 46fb9c5 (Q9: A, https://github.com/PerfectThymeTech/allegro/pull/441#issuecomment-8117127199), including agent decisions Q4 to Q8, the points on layout, upload, time limits and playback, and the rollback limit; decided by Copilot under the standing instruction in #176 (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from the account of marvinbuss, as principle XI allows since version 8.1.0; not a personal decision of marvinbuss
- 2026-12-27 — review deferral approved in the same comment: the independent security and privacy reviews move to #273 and must be finished there before the evaluation setting is first switched on; marvinbuss adds both to its list; it covers neither merging nor switching anything on
- 2026-12-27 — guidance with the approval: each task is checked with ci.py quick and the changed test files, for T003 also the browser tests of Datasets and of the recording playback; CI runs the full ci.py test on the finished work; simple tests; a push after every task and the converge pass at the end
- 2026-12-27 — resumed: scope compared with issue #318, #176, the answers on the pull request and the full diff; unchanged, spec, plan and tasks still match 46fb9c5; main has not moved; next T001
- 2026-12-27 — T001: scope compared before the task: issue, answers, approved design at 46fb9c5 and the whole diff are unchanged. The new test failed first, because only the first bad turn was kept, then all 28 tests of the import file passed. A file with 200 refused lines of 50 turns each is checked in about 0.6 s. Ruff passes. The quick run was still going at this push; its result follows with T002.
- 2026-12-27 — T002 scope compared with issue 318, the answers in P318C1, the design approved at 46fb9c5 and the full diff: unchanged, no gate reopened
- 2026-12-27 — T002 code pushed before its tick so that the work is safe: the 413 affected management tests passed; the tests were written after the code, so no failing run came first; ci.py quick for T001 and T002 together is still running, and T002 is ticked only after it passes
- 2026-12-27 — T002 done: ci.py quick for T001 and T002 passed in two parts on the same code, first the backend with 1760 tests, then the management half with the function and arguments that ci.py uses, exit code 0; the first management start had failed because the worktree had no environment; T001 alone never had a complete quick run
- 2026-12-27 — T003 scope compared with issue 318, the answers in P318C1, the design approved at 46fb9c5 and the full diff: unchanged, no gate reopened
- 2026-12-27 — T003 code pushed before its tick so that the work is safe: 236 tests of clips, datasets, import and recordings passed, with the browser tests of the recording playback, and the 7 browser tests of Datasets with the new keyboard journey in both themes at 320 px; form and player looked at in both themes, narrow and wide; the code was written before its tests, then two new state tests found a real fault, a wait message that stayed after the clip had arrived, which is fixed; ci.py quick is still running
- 2026-12-27 — T003 done: the management half of ci.py quick passed on the code of T003 with exit code 0, run with the function and arguments that ci.py uses; the backend half was not repeated to the end, because no file of the backend or of its tools changed since its passed run for T002
- 2026-12-27 — T002 and T003 note: the WAV header is read with struct instead of the wave module that the plan names; both are in the standard library, the accepted format, limits and refusals are as approved, so no gate is reopened
- 2026-12-27 — T004 scope compared with issue 318, the answers in P318C1, the design approved at 46fb9c5 and the full diff: unchanged, no gate reopened
- 2026-12-27 — T004 done: tests first, 4 failed for the expected reasons before the change (no count of audio cases, audio cases still in the run, no note in the details); on the finished code the 584 tests of the quickstart and of the stays-off list passed and the management half of ci.py quick passed with exit code 0; the backend is unchanged since its passed run for T002
- 2026-12-27 — implementation complete
- 2026-12-27 — converge pass 1, full, on a732014: three gaps. FR-008 (HIGH): the clean-up did not notice a stored version whose cases are missing, so a used clip could look unused. FR-002 (MEDIUM): a valid file with two note parts of the same name was refused. Plan, page (LOW): a failed upload without an answer said that nothing was stored. Reopened T002 and T003 for these outcomes, without a change of their wording
- 2026-12-27 — converge pass 1, checked and no gap: the limit of 200 dataset versions counts before datasets with only audio cases are left out, as the approved T004 says; a line of the import with more than 50 turns is refused for its length, because checking a list without a limit turn by turn would be unbounded
- 2026-12-27 — fixes of converge pass 1: the new cases failed first for the clean-up and the note parts. The text of a failed upload was changed together with its browser step, which was not run before the change. Then 220 tests of clips, datasets, runs and page state and 7 browser tests of Datasets passed. The full quick run for T003 has also ended with exit code 0
- 2026-12-27 — implementation complete after the fixes of pass 1
