---
feature: 130-datasets-page
issue: 130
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
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 130-datasets-page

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

- 2026-12-26 — specified from issue #130; no earlier feature directory or approved design
- 2026-12-26 — clarify round 1: 4 question(s) posted (P130-C1)
- 2026-12-26 — clarify round 1: 4 answered, 0 deferred (P130-C1, @marvinbuss); issue, answers and spec compared: scope unchanged, generated variants moved from #145 to #356
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks created or updated
- 2026-12-26 — tasks corrected before analyze pass 1: they now name each constrained field of data-model.md, as /speckit-tasks requires; behavior and checks unchanged
- 2026-12-26 — analyze pass 1 on afb6b0c: F1 (MEDIUM, an unclear save was compared only with the latest version) and F2 (MEDIUM, no planned proof that the page stays off); every requirement has a task, no size limit exceeded
- 2026-12-26 — agent decision Q5 (F1, MEDIUM): after an unclear save, read exactly the version it would have created — someone else may have saved since, and the case must never be added twice
- 2026-12-26 — agent decision Q6 (F2, MEDIUM): name the existing tests that prove the page stays off, instead of writing new ones — they already cover it (constitution X)
- 2026-12-26 — plan and tasks updated for Q5 and Q6; scope compared with issue #130 and the answers to P130-C1: unchanged
- 2026-12-26 — analyze pass 2 on 626a1eb: F1 and F2 resolved; F3 (LOW, T005 tied the older-version notice to read-only details, which a tester also has on the latest version)
- 2026-12-26 — agent decision Q7 (F3, LOW): show the read-only notice only while an older version is open — the spec asks for it only there
- 2026-12-26 — analyze pass 3 on 1e59089: F3 resolved; F4 (LOW, the plan's reading order put the older-version notice after the facts, its layout above the details)
- 2026-12-26 — agent decision Q8 (F4, LOW): read the notice before the details — it matches the layout, and people learn first that the version is old
- 2026-12-26 — plan updated for Q8; tasks compared with it: no change needed
- 2026-12-26 — analyze passed after 4 pass(es) on abd90d6; waiting for approval; checklists have no unchecked items
- 2026-12-26 — planned disabled increment (constitution X), not yet approved: the page needs the v2 shell (#297) and the evaluation setting (#273), both off everywhere. Proof: the stays-off tests in quickstart.md. Undo: leave either unselected or revert. Deferred: independent privacy review of the shown author names, owner @marvinbuss, due under #273 before activation
- 2026-12-26 — implementation approval posted as Q9 for abd90d6
- 2026-12-26 — approved for implementation by @marvinbuss personally (Q9: A, design abd90d6, https://github.com/PerfectThymeTech/allegro/pull/358#issuecomment-8088027758); he also confirmed the answers to Q1 to Q4 as his own. Q5 to Q8 stay agent decisions: part of the approved design, not listed for him one by one
- 2026-12-26 — disabled increment (constitution X) approved by @marvinbuss personally in the same comment: the independent privacy review of the shown author names is deferred to #273. Nobody may switch the evaluation setting on before it; he names a reviewer other than himself later. Merging and activation aren't covered
- 2026-12-26 — scope compared before T001: issue #130 (unchanged since the approval), the approval comment, the design at abd90d6 and the diff with main at 38435e8 (#182, conversation records): unchanged
- 2026-12-26 — implement session: T001–T002 (Phase 1: US1)
- 2026-12-26 — T001 scope check: the diff adds only state/datasets.py and its unit test; unchanged against the issue and the design approved at abd90d6
- 2026-12-26 — T001 observed: 12 unit tests pass; the state and its tests were written together, so instead of a first red run 8 behaviors were broken on purpose and 7 made their test fail; without the state's own role check the service still refuses, so no data leaks
- 2026-12-26 — T001 check: ci.py quick passes in its own workspace (backend 1541 tests; management suite exit 0)
- 2026-12-26 — T002 scope check: unchanged; the task covers the approved page, its registration, tests and guides only
- 2026-12-26 — T002 first run: tests/browser/test_datasets.py failed because /datasets answered 404 before the page existed
- 2026-12-26 — T002 done: the browser journey passes, including the open point of the design: a trace showed that the linked ID is stored while signed out, put back before the router reads the address and then deleted. Registry, frame, session and composition tests, the management quick suite and ci.py check (1941 passed, 9 skipped) pass; the legacy registry is unchanged. The container image test was updated but not run here
- 2026-12-26 — paused after T002: Phase 1 done
- 2026-12-26 — resumed: T003, started by the automatic continuation (https://github.com/PerfectThymeTech/allegro/pull/358#issuecomment-8088835233); main had nothing new
- 2026-12-26 — implement session: T003–T004 (Phase 2: US2)
- 2026-12-26 — T003 scope check: issue, approved design at abd90d6 and full diff compared with complete history; unchanged. T003 covers only the approved changes in the page state
- 2026-12-26 — T003 evidence: the new unit tests failed first (14 of 25). They then showed that adding to a dataset with cases would have been refused, because Reflex hands state values to the service as proxies; fixed with plain copies. All 25 pass, and mypy, Ruff and ci.py quick pass. The quick run's management part also contained the T004 page.
- 2026-12-26 — T004 scope check, made on the finished diff before its commit: the issue, the approval at abd90d6 and the design are unchanged. The page and tests stay within FR-007 to FR-010 and FR-014, evaluation_store.py, frame.py and composition.py are untouched, and no gate reopens.
- 2026-12-26 — T004 evidence: the browser journey adds a case by keyboard, meets a conflict that keeps the text, saves, and removes a case after confirming; focus returns as planned and axe finds nothing in the dialog. The journey was first run after the page was built, so it was not seen failing for the missing dialogs. A throwaway check in both themes and at 320 px found no overflow, and a click outside keeps the typed text. ci.py quick and ci.py check pass.
- 2026-12-26 — paused after T004: Phase 2 done. The tick and evidence of T004 follow its code commit 40db6df separately. Next: T005 (Phase 3).
- 2026-12-26 — resumed: T005
- 2026-12-26 — implement session: T005 (Phase 3: US3)
- 2026-12-26 — scope check before T005: issue #130, the approval at abd90d6 and the approved design are unchanged; the diff so far covers T001 to T004; main has nothing new; T005 stays in the page and state modules and their two tests; no gate reopens
- 2026-12-26 — T005 evidence: the tests came first. 6 unit tests failed on the missing open_versions, and the browser journey failed in both themes on the missing Versions button. The journey then showed a fault the unit tests missed: the row number reached the handler as a number, so choosing a version did nothing; fixed. Final code: 30 unit and 3 browser tests, ci.py quick, ci.py check and the secret scans pass
- 2026-12-26 — T005 layout: looked at in both themes and at 320 px next to the issue's images. Versions stands after the facts, as the plan's reading order says, not in the card heading as in the images. The contrast check covers the dialog and the details; the helper can't measure the gradient of New dataset, which this task doesn't change
- 2026-12-26 — paused after T005: Phase 3 done
- 2026-12-26 — resumed: T006, started by the automatic continuation (https://github.com/PerfectThymeTech/allegro/pull/358#issuecomment-8089948414); main had nothing new
- 2026-12-26 — implement session: T006 (Phase 4: Documentation)
- 2026-12-26 — scope reassessed before T006: issue #130, the approval at abd90d6 and the design are unchanged, main has nothing new, and T006 changes only the two guides; no gate reopens
- 2026-12-26 — T006 done: configuration guide describes reading, changing and versions of datasets, the v2 shell, the setting and #273; testing guide lists the browser suite; stays-off tests pass (management 154, tools 2); ci.py check passes including the documentation checks (tools 1941 passed, 9 skipped)
- 2026-12-26 — implementation check: a source without datasets said so but didn't name the way back (spec edge case, FR-012). The browser journey failed on this first (row 'No dataset has this source.'), and passes since the row adds 'Choose All.'. In scope; no approved task or design wording changed
- 2026-12-26 — flaky test fixed: in 2 of 5 runs of the unchanged T005 journey, axe measured the Versions dialog at 90% opacity while it faded in (4.39:1; the settled colour passes). The test now waits for the animation, with the same checks; 10 of 10 runs pass in both themes. No product defect
- 2026-12-26 — checks on this change: ci.py quick exit 0, ci.py check exit 0 (before the test's added wait, run again in converge), datasets browser journey passes; secret scans clean
- 2026-12-26 — scope reassessed before completion: issue #130, the design approved at abd90d6 and the full diff to origin/main agree. Only task ticks differ in spec, plan and tasks; evaluation_store.py, frame.py and composition.py are unchanged; nothing is outside the approved scope
- 2026-12-26 — implementation complete
