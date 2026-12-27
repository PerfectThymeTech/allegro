---
feature: 140-simulated-callers-page
issue: 140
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
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 140-simulated-callers-page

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

- 2026-12-27 — agent decision (visual): strip on top, list left, editor right; no diagram — the issue's images show this layout and docs/architecture.md already shows the storage
- 2026-12-27 — clarify round 1: 3 question(s) posted (P140-C1)
- 2026-12-27 — scope compared on resume with issue 140, linked issues 119 and 131, their merged specs, the answers in PR 431 and the full diff: unchanged, same impacts, no reset
- 2026-12-27 — Q1 to Q3 integrated from https://github.com/PerfectThymeTech/allegro/pull/431#issuecomment-8113568322: posted from @marvinbuss's account, decided by Copilot under the standing instruction in issue 176 (comment 8077649685), not personal decisions of @marvinbuss
- 2026-12-27 — clarify round 1: 3 answered, 0 deferred (P140-C1; posted from @marvinbuss's account, decided by Copilot under the standing instruction in issue 176)
- 2026-12-27 — agent decision Q4 (judges of a new caller when some can block a release): those of them that fit the caller — it keeps the default of the issue, limited by answer Q3
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — agent decision Q5 (shared edits): two small shared modules for Judges and Simulated callers, and the channel and fit checks in EvaluationService — the instructions in PR 431 ask for sharing and a server check, which goes beyond the issue's 'shared edits only in page_registry.py and the docs'
- 2026-12-27 — plan: code starts only from a main that contains #418, because the plan uses its EvaluationService.wrote
- 2026-12-27 — plan done: plan.md, research.md, data-model.md, quickstart.md; contract and diagram not required
- 2026-12-27 — tasks done: T001 to T005 in 4 phases, one push each
- 2026-12-27 — analyze pass 1 at 4a79c6c: 0 CRITICAL, 0 HIGH, 3 MEDIUM, 2 LOW; tasks reopened for the fixes
- 2026-12-27 — agent decision Q6 (A1, MEDIUM): the live revision is read in a background event and a test covers slow reads — the spec's edge case had no task, and a slow read would block selecting a caller
- 2026-12-27 — agent decision Q7 (A2, MEDIUM): a chosen judge that was archived is read once by its ID for its name — the list of judges doesn't contain it, and the editor must know what to remove
- 2026-12-27 — agent decision Q8 (A3, MEDIUM): the plan names threats and cost in one place — the constitution asks for this analysis for Enhanced work; the controls were already planned
- 2026-12-27 — agent decision Q9 (A4, LOW): one keyboard journey in both themes, the other browser tests in one theme — T005 called it the only browser journey
- 2026-12-27 — agent decision Q10 (A5, LOW): the archive question says that unsaved changes are lost — as on Judges, and typed text is never lost without a question
- 2026-12-27 — tasks done again after the fixes of pass 1
- 2026-12-27 — analyze passed after 2 pass(es) at 57333b0: no findings, 5 tasks within the size limits; waiting for approval
- 2026-12-27 — proposed, not yet granted: defer the independent privacy review of the editor's name and ID to #273. Owner @marvinbuss, who names another reviewer. Inactive: no environment selects v2 or sets CALLER_EVALUATION_STORAGE, and no app identity may use the evaluation containers. Undo: revert the pull request. Until the review: no activation, no access, no stored callers in an environment
- 2026-12-27 — approved for implementation: Q11 A for the design at 57333b0 with Q4 to Q10 (https://github.com/PerfectThymeTech/allegro/pull/431#issuecomment-8114062729). Decided by Copilot under the standing instruction in issue 176 (comment 8077649685) and posted from the account of marvinbuss, as constitution XI allows; not a personal decision of his. Doesn't cover merging or switching anything on
- 2026-12-27 — deferral granted with Q11 A: the independent privacy review of the editor's name and ID goes to #273. Owner marvinbuss, who names another reviewer and adds the entry there. It must be done before the evaluation setting is switched on, access to its containers is granted or callers are stored in an environment. Undo: revert the pull request
- 2026-12-27 — instructions with the approval: the branch of #418 is merged here instead of waiting for it, as a single exception to the start condition in tasks.md; ci.py quick, the changed test files and the browser tests of the page replace ci.py check and the full test run as the check of each task; main is merged before the last push only if it contains #418
- 2026-12-27 — resumed: T001; scope compared with issue 140, the design at 57333b0 and the diff (artifacts only): unchanged, no gate reopens
- 2026-12-27 — T001 done: a caller for both channels and a judge that does not fit are refused by the service, both seen failing first; Judges uses the shared modules with its two test files unedited. Passed: 199 tests in test_evaluation, test_judges_state and test_frame_components, 5 Judges browser tests, ci.py check. The quick run of the backend, which this change does not touch, was stopped here after 8 minutes without an end; the quick tests of management ran alone, with only the 10 failures for a missing .web folder that main has too in this sandbox
- 2026-12-27 — scope compared before T002: issue 140, approved design at 57333b0 and the diff agree; no new impact
- 2026-12-27 — T002 evidence: page list, frame, state and tester browser tests ran; 300 passed, two page lists were then corrected and passed on a second run; one failure needs the missing web build folder and is unrelated; mypy and ruff clean. The state module already holds the editing part of T003, which no page uses yet
- 2026-12-27 — scope compared before T003: issue 140, approved design at 57333b0 and the diff agree; no new impact
- 2026-12-27 — T003 evidence: 106 state, model and browser tests of callers and Judges passed, among them a save, a conflict, a lost answer, an archived judge and leaving with unsaved text; the accessibility check found a link without underline, which is fixed; mypy and ruff clean
- 2026-12-27 — scope compared before T004: issue 140, approved design at 57333b0 and the diff agree; no new impact
- 2026-12-27 — T004 evidence: 114 state, model and browser tests of callers and Judges passed, among them a new caller with and without a fitting judge, a repeated first save, a tester who opens a new caller and an archived caller; a judge mark was cut off at 320 px, which is fixed; the archive menu is shared with Judges; mypy and ruff clean. The browser part of adding and archiving is the journey of T005
- 2026-12-27 — scope compared before T005: issue 140, approved design at 57333b0 and the diff agree; no new impact
- 2026-12-27 — T005 evidence: the keyboard journey passed in the light theme at 1280 px and the dark theme at 320 px, with the axe and contrast checks; screenshots of both looked at; it found the cut-off judge mark that T004 fixed. The complete ci.py check ended with exit 0 on this state (1944 passed, 9 skipped)
- 2026-12-27 — off everywhere (constitution X): the settings contract test passed (7), so no Terraform file names the evaluation setting; this pull request adds nothing under code/infra to the branch of #418, which was compared because it is merged here and not yet on main; the page has no legacy entry in the page registry, so the legacy console does not show it
- 2026-12-27 — implementation complete
