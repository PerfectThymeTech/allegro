---
feature: 180-wcag-22-aa-check
issue: 180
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
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 180-wcag-22-aa-check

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

- 2026-12-28 — scope: compared issue #180, its four scope comments and the standing instruction on #176 with the spec; new intent and interaction, so standard evidence. Cloud sessions may not decide under that instruction, so a person answers
- 2026-12-28 — agent decision (visual): keep the look; only size, distance and scroll margin change in shared parts — the issue allows nothing else, and Q1 asks about the one possible new control
- 2026-12-28 — clarify scan 1: measured the ten pages as loaded at 1440 and 320 px in the light theme; no focused control completely covered, small controls close to others only on the Studio canvas
- 2026-12-28 — clarify round 1: 5 question(s) posted
- 2026-12-28 — clarify round 1: 5 answered (Q1 A, Q2 A, Q3 A, Q4 B as an open point of #297, Q5 A), 0 deferred; source: PR #509 comment 8162999294, posted from marvinbuss's account, decided by Copilot under the standing instruction on #176
- 2026-12-28 — agent decision (visual): the row of four Move buttons sits below the name and labels and above the tabs of the inspector, with the look of the small icon buttons; Q1 sets the buttons and their place in the inspector — always visible there and no new pattern
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions. The status needs the full Git history: in a shallow clone it reports a malformed scope
- 2026-12-28 — plan created: one shared check of all pages, the covered focus under the session warning, Move buttons and the outline; a trial found that a dragged card jumps back on the next selection, which the plan corrects
- 2026-12-28 — tasks created: three tasks, one per pushed change
- 2026-12-28 — agent decision Q6 (C1, MEDIUM): list everything that can be dragged, with its way without dragging, in research.md — SC-003 can't be checked without it
- 2026-12-28 — agent decision Q7 (C2, MEDIUM): T003 also proves its test with the fifth flaw of the quickstart — SC-005 asks for it
- 2026-12-28 — agent decision Q8 (U1, LOW): T001 and T003 name the test files of the changed parts — the first selectors picked 1365 and 707 tests; CI runs the complete suite
- 2026-12-28 — analyze pass 1: 3 findings (2 MEDIUM, 1 LOW), all settled as agent decisions Q6 to Q8; no size limit exceeded
- 2026-12-28 — agent decision Q9 (F1, LOW): the plan names what the trial left out — the approval should rest on what was measured
- 2026-12-28 — analyze pass 2: 1 finding (LOW), settled as agent decision Q9; the plan's wording changed and no task is affected, so the task list stays as it is
- 2026-12-28 — analyze passed after 3 pass(es); waiting for approval of the spec, plan and tasks at 8c160b1 (Q10)
- 2026-12-28 — approved for implementation by marvinbuss (Q10 A) at design 8c160b1; source: PR 509 comment 8163544542, posted from his account, decided by Copilot under the standing instruction on issue 176. It doesn't cover merging
- 2026-12-28 — scope reassessed on resume: issue 180 and its comments, the approved design at 8c160b1 and the diff agree; no code yet, main has not moved; same evidence
- 2026-12-28 — T001: the check first failed only at 320 px, where the session warning covered the link open Test Lab. The warning now shares the focus protection of the confirmation, also for the opened sidebar. The shared menus and dialogs had no finding. 998 named tests and 14 toast tests passed. With the first flaw the focus check failed at 320 px, with the second the size check failed in the top bar; both undone. No name with 2.1 is left
- 2026-12-28 — Scope compared before T002: issue, approved design and diff agree, nothing new. T002: 14 cases passed. With the other background painted first all 12 cases failed, with a plain button background both themes failed; both undone
- 2026-12-28 — Scope compared before T003: issue, approved design and diff agree, nothing new
- 2026-12-28 — T003: the three new tests failed first for the expected reasons: no buttons, the card jumps back, the canvas does not move. The named files then had 3 failures of 107: a focused button in the inspector ended under its footer when a new label made the open tab lower, and the link Set in Channels was 16 px high at 320 px, found by the size check in both themes. Corrected with a scroll distance and a minimum height in the inspector. Afterwards the 31 tests of test_wcag and test_studio_inspector pass; test_studio and test_configuration_editor passed before these two style changes and run again in CI. ci.py check passes. With the fifth flaw the test of the dragged card failed; undone. Browser look at 320 px in both themes and 1440 px in dark: a card moved to the edge stays after a selection and a reload, and all 13 outline items come fully into view at 200 percent
- 2026-12-28 — Implementation detail of T003: a finished move is merged into the state of the canvas instead of being read from the storage again, so a card also stays without storage. Same result as plan step 8; no design change
- 2026-12-28 — paused after T003: session time budget. main merged up to 1314111 without conflicts. Still open: ci.py quick once, the unit tests of the management app on this machine, CodeQL, scope comparison, implementation complete and the converge pass
- 2026-12-28 — resumed: converge pass, on the maintainer's comment 8164830686
- 2026-12-28 — Scope compared on resume: issue 180 with its comments, the approved design at 8c160b1 and the whole diff at dc4438a agree; main has not moved since 1314111; nothing new, same evidence
- 2026-12-28 — Checks on dc4438a: ci.py check passes. Of the test files that the tasks name, those not repeated since the last style changes pass: test_studio and test_configuration_editor 76, test_preferences and test_frame 61, toast and confirmation 14, first paint and main button 14, and test_theme of the unit tests. ci.py quick and the complete unit tests of the console were skipped on the maintainer's instruction in comment 8164830686; the full suite runs in CI. Two trials beyond the check, not kept: with the session warning open no control is covered on any page or in the inspector, in light at both widths; tabbing backwards and measuring the legend, table rows, slider and player finds nothing
- 2026-12-28 — The CI run 52388478109 on dc4438a was cancelled before its tests finished, not by a push; it proves nothing, so the next push starts a new one
- 2026-12-28 — implementation complete: 3/3 tasks
