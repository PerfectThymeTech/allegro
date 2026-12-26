---
feature: 151-studio-toolbar
issue: 151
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
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 151-studio-toolbar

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

- 2026-12-26 — specified from issue #151; scope compared with the issue and its images: no difference
- 2026-12-26 — clarify round 1: 5 question(s) posted (presentation P151-C1)
- 2026-12-26 — resumed: scope compared again with issue #151, its images and the branch: no difference
- 2026-12-26 — clarify round 1 answered: Q1 A, Q2 B, Q3 A, Q4 A, Q5 A (P151-C1, https://github.com/PerfectThymeTech/allegro/pull/351#issuecomment-8083949854, posted from @marvinbuss's account under the standing instruction in #176); spec.md updated, including the change to #136 FR-005 and FR-007
- 2026-12-26 — clarify round 1: 5 answered, 0 deferred
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks created or updated
- 2026-12-26 — analyze pass 1 at ddf01f4f: F1 (MEDIUM) SC-003 has no task; F2 (LOW) two edge cases have no task; size within limits
- 2026-12-26 — agent decision Q6 (F1, MEDIUM): T002 compares the bar with the existing publishing validation — it proves SC-003 without a new rule
- 2026-12-26 — agent decision Q7 (F2, LOW): T003 checks the leave warning and T005 closing a dialog without saving — the planned tests cover both
- 2026-12-26 — analyze pass 2 at 59ac40b8: no findings; FR-001 to FR-012, SC-001 to SC-004 and all edge cases covered
- 2026-12-26 — analyze passed after 2 pass(es); waiting for approval (presentation P151-A1)
- 2026-12-26 — approved for implementation (P151-A1 Q8: A, https://github.com/PerfectThymeTech/allegro/pull/351#issuecomment-8084159756, design revision 59ac40b8, including agent decisions Q6 and Q7); decided by Copilot under the standing instruction in #176 and posted from @marvinbuss's account; not covered: merge and switching v2 on
- 2026-12-26 — scope reassessed: issue #151, the design at 59ac40b8 and origin/main are unchanged; the approval adds two working instructions (merge main before T004, count read stays in the background), both inside the plan
- 2026-12-26 — implement session: T001–T001 (Phase 1: US1 — add from one menu)
- 2026-12-26 — T001 done: Add menu with five dialogs; 32 unit tests pass and mutations of closing, selection and unavailable entries fail them; ci.py test passes (backend 1154, management with the unchanged legacy editor tests); menu, refusal and focus return seen in Chromium in both themes at 1440, 800 and 360 px
- 2026-12-26 — paused after T001: Phase 1 done, one phase per session; next T002
- 2026-12-26 — resumed: T002 (automatic continuation 1); scope reassessed: issue #151, the design at 59ac40b8, the approval and origin/main are unchanged and the diff holds only T001
- 2026-12-26 — implement session: T002–T002 (Phase 2: US2 — see and fix problems)
- 2026-12-26 — T002 evidence: tests first failed on the missing module; now 51 unit tests pass and six mutations of the module (entry agent listed once, named ids, still-has-the-problem, route value, role, blank description) are each caught; the 12 browser tests of test_studio pass; ci.py check passes. Seen in Chromium at 1440 px in both themes and at 1100, 800 and 360 px in the light theme: no page scroll, no console error, focus stays on the page after a fix
- 2026-12-26 — T002 known limit: publishing also refuses a missing or foreign entry agent on a disabled community, which the approved spec (enabled communities) and graph_view.invalid don't name; the editor refuses the changes that would create it
- 2026-12-26 — merged main (#321, #339) without conflicts; on the merged code ci.py test and ci.py check pass and CodeQL reports no alerts for T002
- 2026-12-26 — paused after T002: Phase 2 done, one phase per session; next T003
- 2026-12-26 — resumed: T003 (automatic continuation 2); scope reassessed: issue #151, the design at 59ac40b8 and the approval are unchanged and the diff holds only T001 and T002; merged main (#335) without conflicts, as the approval asks before T004
- 2026-12-26 — implement session: T003–T005 (Phase 3: US3 — test and notice from anywhere)
- 2026-12-26 — T003: tests failed first (no test_agent); then 53 unit and 13 Studio browser tests pass and ci.py quick passes. In Chromium a dirty draft raises beforeunload, Cancel stays, and the unsaved changes survive a visit to the Test Lab. Full ci.py test runs on the finished phase.
- 2026-12-26 — T004: tests failed first (no StudioCountState); then 146 unit tests and the Studio and frame browser suites (51) pass. In Chromium the count shows on six pages, unsaved changes win over the read, and the console has no errors. ci.py quick passed on the second run: the first failed only in the backend voice test test_a_delegation_gets_a_quiet_handover, which passes alone 3 of 3 times; this branch changes no backend code.
- 2026-12-26 — T005 done: keyboard journey in both themes; page compared with the images of #151 in both themes at 1440x900 and 1100x700. ci.py test exit 0 and ci.py check exit 0 on this code, secret scan clean. CodeQL timed out this session: no result for T003-T005
- 2026-12-26 — scope reassessed before closing implement: issue #151, the approved spec, plan and tasks (59ac40b8) and the full diff agree; edits stay in the planned files, no new rule, setting, API or shared helper; no escalation
- 2026-12-26 — implementation complete
- 2026-12-26 — paused before converge pass 1: session time budget. Merged main (#193, Terraform; no application code), its delivery tests pass. Converge still needs a fresh ci.py test and ci.py check, and a CodeQL result for T003-T005
- 2026-12-26 — resumed: converge pass 1 (automatic continuation 3); scope reassessed: issue #151 and the design approved at 59ac40b8 are unchanged (only task ticks differ) and the diff stays in the planned files; no escalation. Merged main (#320, Channels page) without conflicts. GitHub's CodeQL check passes on 111b23d5, so T003-T005 now have a security result
