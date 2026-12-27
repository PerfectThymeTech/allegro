---
feature: 415-studio-minimap-focus
issue: 415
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
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 415-studio-minimap-focus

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

- 2026-12-27 — scope: issue #415 and pull request #438 decide it, as https://github.com/PerfectThymeTech/allegro/pull/438#issuecomment-8116620577 asks. The scope record cites FR-012 of the approved spec 162, because it accepts a document in the repository but no issue. Track standard: editors see the canvas behave differently.
- 2026-12-27 — agent decision (visual): the result in the image of pull request #438, cards above or left of the minimap — it is what the issue asks for and changes no color, text or control
- 2026-12-27 — clarify passed after 0 round(s): the issue, the approved specs 162 and 164 and the comment above settle every choice; the scan found no question
- 2026-12-27 — reproduction {"requirement":"specs/162-studio-lenses-zoom/spec.md#FR-012","test":"code/management/tests/browser/test_studio.py::test_the_focused_button_and_all_cards_stay_clear_of_the_toolbar_and_the_minimap","revision":"commit:038eb6e904c958401e1c803eba23bf0ca49cac47","expected":"Whatever gets the keyboard focus on the Studio canvas is visible, Fit to screen puts no card behind the toolbar or the minimap, and removing a handover removes only the confirmed row.","actual":"The Collapse button had the keyboard focus behind the minimap and the canvas did not move within 30 seconds; the test stopped there, before Fit to screen.","result":"fail"}
- 2026-12-27 — evidence without the fix, from scratch copies with the same application files as 038eb6e: (1) with the focus step left out of the browser test, the card of gamma was behind the toolbar or the minimap after Fit to screen at 1280 x 720. (2) test_handover_rows.py gave 13 failed, 27 passed, but only because remove() now takes the kind too. With the old call, confirming gamma removed the handover to Peer, which is the reported defect. With the fix, the new browser test, the covered-card test and test_handover_rows.py gave 43 passed.
- 2026-12-27 — plan created: it describes the fix that is already on the branch; short research, data model and quickstart as the standard track asks
- 2026-12-27 — tasks created: T001 the tests that fail without the fix, T002 the fix. Both stay open until the approval.
- 2026-12-27 — analyze passed after 1 pass(es) at 5f0271f9: no findings; FR-001 to FR-003 and SC-001 are covered by T001 and T002. Waiting for approval (Q1).
- 2026-12-27 — approved for implementation by the account of @marvinbuss, Q1: A at https://github.com/PerfectThymeTech/allegro/pull/438#issuecomment-8117125685: spec, plan and tasks at 5f0271f9, including the visual agent decision. Decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685 and posted from the account of @marvinbuss, as principle XI allows since version 8.1.0. Not a personal decision of @marvinbuss. Merging is not covered. The same reply accepts showing the wrong fit and the wrong removal in scratch copies.
- 2026-12-27 — scope compared before T001 and T002: issue #415 is unchanged since it was specified, spec, plan and tasks equal the design approved at 5f0271f9, and the diff to origin/main at 7f6e6833 outside this directory is the same six files the plan names. No impact was added, so the standard track and all its evidence stay. No checklist gained an open item.
- 2026-12-27 — T001 done: the tests are byte-identical to those that failed at 038eb6e; the reproduction and the two results from scratch copies are recorded above and were accepted with the approval
- 2026-12-27 — regression {"requirement":"specs/162-studio-lenses-zoom/spec.md#FR-012","test":"code/management/tests/browser/test_studio.py::test_the_focused_button_and_all_cards_stay_clear_of_the_toolbar_and_the_minimap","revision":"snapshot:a59f3293a1824e6a8d5f07a5c37c74c6b8128154c005edee8726d36e9b0f4d45","expected":"Whatever gets the keyboard focus on the Studio canvas is visible, Fit to screen puts no card behind the toolbar or the minimap, and removing a handover removes only the confirmed row.","actual":"Whatever gets the keyboard focus on the Studio canvas is visible, Fit to screen puts no card behind the toolbar or the minimap, and removing a handover removes only the confirmed row.","result":"pass"}
- 2026-12-27 — T002 done: the fix is unchanged since 139471c; test_studio.py and test_handover_rows.py pass (91 passed) and ci.py check passes (1955 passed, 9 skipped)
