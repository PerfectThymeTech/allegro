---
feature: 370-studio-focus-return
issue: 370
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 3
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

# Gate ledger: 370-studio-focus-return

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

- 2026-12-26 — clarify passed after 0 round(s): issue #370 and spec 136 (FR-006, FR-007, SC-003) settle the outcome, track, method, files and exclusions, and nothing visual is new, so no question is open. The files allowed by the issue include the canvas code that the configuration editor shares.
- 2026-12-26 — plan created: keep each node's measured size when new canvas data arrives, in useCallerGraphView. Planning evidence from scratch copies, not the branch: with the size measurements held back, closing the inspector hid the card and lost the focus in every run without the fix (1440 and 800 pixels). With the fix the same test passed, and so did all 35 selected tests of test_studio.py and test_configuration_editor.py.
- 2026-12-26 — tasks created: T001 failing regression, T002 fix, T003 verification under load.
- 2026-12-26 — agent decision Q1 (F1, LOW): name the restored keyboard journey under Principle XVII in the plan — the plan called that principle unaffected, but focus is part of it
- 2026-12-26 — agent decision Q2 (F2, LOW): add mypy to the checks of T002 — each push then passes the static checks on its own
- 2026-12-26 — agent decision Q2 superseded before approval: finding F2 was wrong, ci.py check already runs mypy and Ruff on the management application (code/.pre-commit-config.yaml), so T002 names only that command
- 2026-12-26 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-26 — planning evidence from scratch copies under load: test_editing_with_the_keyboard_only passed 10 of 10 runs with the trial fix and 10 of 10 without it, so load alone did not reproduce the failure; the forced test did, every time
- 2026-12-26 — approval requested as Q3 for the design at 1f6f2a88
- 2026-12-26 — approved for implementation by @marvinbuss's account [Q3: A](https://github.com/PerfectThymeTech/allegro/pull/377#issuecomment-8092681498) at 1f6f2a88: spec, plan and T001-T003, including agent decision Q1. Decided by Copilot under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) to apply recommended options; not a personal review by him. No merge.
- 2026-12-26 — scope reassessed at the resume: issue #370, FR-007 of spec 136 and the design are unchanged since 1f6f2a88; main has nothing new (#351 has not landed) and the diff holds only this feature's artifacts. The requested check of a card that changes its size at the same moment verifies the approved design and adds no scope. No gate reopens.
- 2026-12-26 — implement session: T001-T003 (phases 1 and 2). The approval comment asks for all three tasks and the converge pass, so this session goes past the usual one-phase limit.
- 2026-12-26 — reproduction {"requirement":"specs/136-agent-studio-canvas/spec.md#FR-007","test":"code/management/tests/browser/test_studio.py::test_the_card_keeps_the_focus_when_closing_brings_new_nodes","revision":"snapshot:3bb7d52038218ceacaa801bf44857ff5c353fa7d83a77d770dbdcb793caf871e","expected":"When the Studio inspector closes, the card that opened it is visible and has the keyboard focus, even if new canvas data arrives at that moment.","actual":"The card that opened the inspector stays hidden after the new canvas nodes arrive and cannot keep the keyboard focus; both widths fail in 2 of 2 runs.","result":"fail"}
- 2026-12-26 — T001 done: the new test fails at 1440 and 800 pixels in 2 of 2 runs because the card stays hidden, not in setup; ci.py check passes (1941 passed, 9 skipped)
- 2026-12-26 — regression {"requirement":"specs/136-agent-studio-canvas/spec.md#FR-007","test":"code/management/tests/browser/test_studio.py::test_the_card_keeps_the_focus_when_closing_brings_new_nodes","revision":"snapshot:fb85fc608b32dcf4f2fd8b7c7d5511fae1b509dcfb5802e75deeeee7a081fa09","expected":"When the Studio inspector closes, the card that opened it is visible and has the keyboard focus, even if new canvas data arrives at that moment.","actual":"The card that opened the inspector stays visible and keeps the keyboard focus after the new canvas nodes arrive; both widths pass.","result":"pass"}
- 2026-12-26 — size change checked once, as asked in the approval: with the fix, collapsing a community takes its measured height from 160 to 96 and expanding it back to 160 without help. The handles and the attached edge follow (edge end 80, 48, 80), and all edges match the page without the fix to within 0.001 pixels. Nothing more is needed.
- 2026-12-26 — T002 done: the regression passes at both widths; test_studio.py and test_configuration_editor.py pass (35 passed) with no existing test changed; ci.py check passes (1941 passed, 9 skipped)
- 2026-12-26 — T003 done: with one endless loop per processor (4), 20 of 20 runs in a row of the unchanged keyboard test report 4 passed; the diff of test_studio.py to origin/main only adds 31 lines at the end. The load alone did not reproduce the failure before the fix either (10 of 10 passed), so this only guards against a regression; T001 is the proof.
- 2026-12-26 — scope reassessed on the full diff: issue #370, FR-007 of spec 136 and the design approved at 1f6f2a88 are unchanged (only ticks differ); the diff holds one effect in configuration_graph.py, one test and this feature's artifacts. No gate reopens.
- 2026-12-26 — merged main (#345, #361) and reran the regression on the merged code: both widths pass. The record below replaces the earlier one, which described the result in other words than the expected outcome. Scope and design are unchanged by the merge.
- 2026-12-26 — regression {"requirement":"specs/136-agent-studio-canvas/spec.md#FR-007","test":"code/management/tests/browser/test_studio.py::test_the_card_keeps_the_focus_when_closing_brings_new_nodes","revision":"snapshot:6dd22c68588e46b0a39c208f42404e7003b42965e11790cc6756740af401a67e","expected":"When the Studio inspector closes, the card that opened it is visible and has the keyboard focus, even if new canvas data arrives at that moment.","actual":"When the Studio inspector closes, the card that opened it is visible and has the keyboard focus, even if new canvas data arrives at that moment.","result":"pass"}
- 2026-12-26 — implementation complete
- 2026-12-26 — converge pass 1 started: full; approval authenticated against [Q3: A](https://github.com/PerfectThymeTech/allegro/pull/377#issuecomment-8092681498) at 1f6f2a88, no design drift.
