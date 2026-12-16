---
feature: 123-shared-ui-controls
issue: 123
awaiting: agent
clarify: passed
clarify_rounds: 2
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 5
converge_gap_passes: 1
review_rounds: 12
updated: 2026-12-16
---

# Gate ledger: 123-shared-ui-controls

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

- 2026-12-14 — spec created from issue #123; three NEEDS CLARIFICATION markers from the issue's open questions go to the clarify loop
- 2026-12-14 — clarify round 1: 5 question(s) posted
- 2026-12-14 — clarify round 1: 5 answered, 0 deferred (answers from @marvinbuss in PR comment 7709379412)
- 2026-12-14 — clarify round 2: 2 question(s) posted
- 2026-12-14 — clarify round 2: 2 answered, 0 deferred (answers from @marvinbuss in PR comment 7710774009)
- 2026-12-14 — clarify passed after 2 round(s); fresh scan found no remaining questions
- 2026-12-14 — plan created or updated
- 2026-12-14 — tasks created or updated
- 2026-12-14 — analyze pass 1: 2 finding(s) posted as questions
- 2026-12-14 — analyze pass 1: @marvinbuss chose Q1 A (I1: announce only displayed toasts) and Q2 A (C1: shared disabled and busy matrix) in PR comment 7712460882; tasks revised, analysis reopened, no risks accepted
- 2026-12-14 — analyze passed after 2 passes; I1 and C1 resolved, 40/40 requirements and success criteria covered, 0 unresolved findings; waiting for approval
- 2026-12-14 — approved for implementation by @marvinbuss in PR comment 7713540704
- 2026-12-14 — implement session: T001–T002 (Phase 1: Setup)
- 2026-12-14 — T001: Playwright Chromium ready; 805 theme unit and 94 theme browser tests passed. No gallery on main (9a8c1f7); #188 open, use FR-032 stand-ins until integration.
- 2026-12-14 — paused after T002: Phase 1: Setup done
- 2026-12-14 — resumed: T003 after Phase 1 setup
- 2026-12-14 — implement session: T003–T006 (Phase 2: Foundational prerequisites)
- 2026-12-14 — paused after T006: Phase 2: Foundational prerequisites done
- 2026-12-14 — resumed: T007 after Phase 2 prerequisites
- 2026-12-14 — implement session: T007–T011 (Phase 3: User Story 1 — Actions and labels)
- 2026-12-14 — paused after T011: Phase 3: User Story 1 — Actions and labels done
- 2026-12-14 — resumed: T012 after Phase 3 actions and labels
- 2026-12-14 — implement session: T012–T017 (Phase 4: User Story 2 — Fields and byte feedback)
- 2026-12-14 — paused after T017: Phase 4: User Story 2 — Fields and byte feedback done
- 2026-12-15 — resumed: T018 after Phase 4 fields and byte feedback
- 2026-12-15 — implement session: T018–T025 (Phase 5: User Story 3 — Keyboard operation)
- 2026-12-15 — paused after T025: Phase 5: User Story 3 — Keyboard operation done
- 2026-12-15 — resumed: T026 after Phase 5 keyboard operation
- 2026-12-15 — implement session: T026–T029 (Phase 6: User Story 4 — Confirmations)
- 2026-12-15 — paused after T029: Phase 6: User Story 4 — Confirmations done
- 2026-12-15 — resumed: T030 after Phase 6 confirmations
- 2026-12-15 — implement session: T030–T034 (Phase 7: User Story 5 — Both themes, accessibility and compositions)
- 2026-12-15 — paused after T034: Phase 7: User Story 5 — Both themes, accessibility and compositions done
- 2026-12-15 — resumed: T035 after Phase 7 accessibility and compositions
- 2026-12-15 — implement session: T035–T037 (Phase 8: Documentation and regression checks)
- 2026-12-15 — T037: production export, 981 focused unit checks, 64 Chromium cases, 190 documents and 94 diagrams passed. Full check: 642 tools passed, 4 skipped. Full test: 1,089 backend and 2,413 management passed. No page changes; #188 still open at main 9a8c1f7.
- 2026-12-15 — T037 blocker: no graphical screen reader here. Verified live-region updates, not speech. Both themes still need the manual checks in docs/testing.md (Shared controls gallery).
- 2026-12-15 — implementation complete
- 2026-12-15 — converge pass 1: appended T038 for keyboard-readable narrow labels and T039 for the fully disabled stepper frame
- 2026-12-15 — paused in converge after pass 1: Phase 8 done; T038–T039 need a fresh implementation session
- 2026-12-15 — resumed: T038 after convergence pass 1
- 2026-12-15 — implement session: T038–T039 (Phase 9: Convergence)
- 2026-12-15 — implementation complete
- 2026-12-15 — T038 and T039 passed in both themes. Full local checks: 1,089 backend, 2,413 management and 642 tools tests passed (4 tools skips); 190 documents and 94 diagrams verified. Manual screen-reader speech remains unverified.
- 2026-12-15 — converged after 2 passes; tests green
- 2026-12-15 — review triage: reopened T027 and T037 because the approved two-theme screen-reader speech and focus checks remain unverified; DOM results do not establish speech
- 2026-12-15 — review round 1: 1 applied, 3 rejected, 4 escalated
- 2026-12-15 — review round 1 validation: 66 shared-controls Chromium cases in both themes and 981 focused unit cases passed; screen-reader speech is still unverified
- 2026-12-15 — review round 2: 0 applied, 0 rejected, 1 escalated
- 2026-12-15 — review round 3: 1 applied, 0 rejected, 0 escalated
- 2026-12-15 — review round 4: 0 applied, 0 rejected, 1 escalated
- 2026-12-15 — Review follow-up: explicit edit order and reset signal selected for T040; keyboard outcomes for T041. T027 and T037 still require real speech and focus checks.
- 2026-12-15 — T040: delayed first replies preserved current text, byte feedback and numeric edits in light and dark Chromium. Resetting to the acknowledged value worked; the pre-reset reply did not undo it.
- 2026-12-15 — T041: 72 Chromium cases passed in light and dark, including keyboard outcomes and delayed replies; 987 unit cases, management mypy and focused Ruff passed. Waiting for T027/T037 speech and focus evidence before convergence.
- 2026-12-15 — review round 5: 0 applied, 0 rejected, 1 escalated
- 2026-12-15 — Round 5 follow-up (T040): both text factories now reject invalid static edit and reset IDs at construction. All 54 controls unit cases passed and reactive bindings were verified. T027 and T037 still await manual speech and focus evidence.
- 2026-12-15 — review round 7: 1 applied, 0 rejected, 0 escalated; acknowledged the existing text-control ordering ID fix (58a8e80); 9 focused unit cases passed
- 2026-12-15 — T027: maintainer confirmed in light and dark on 07a98f6 (Chromium 159.0.8154.6, Windows Narrator 10.0.26100.9711) one announcement per displayed toast, no superseded or expiry speech, retained focus and inline-only failure. Recorded the manual results in questions.md.
- 2026-12-15 — FR-029 follow-up to T040: moved the delayed-reply example before the three final compositions. All 12 two-theme order, keyboard, composition and asset checks passed; no change to the controls tested with Narrator.
- 2026-12-15 — review round 8: 1 applied, 0 rejected, 0 escalated; acknowledged the canonical Windows pre-commit fix (#200, f61cb3d) already integrated by ef71458; no code/tools/ diff against main
- 2026-12-15 — T037: maintainer confirmed both themes on 07a98f6 (Chromium 159.0.8154.6, Windows Narrator 10.0.26100.9711); full results in questions.md. The guides match the fixture, product pages are unchanged and #188 is still open (FR-032: second PR integrates shared assets). [Foundation CI on ef71458](https://github.com/PerfectThymeTech/allegro/actions/runs/49610376108): check, frontend and test passed on Windows and Ubuntu, including 1,089 backend and 2,429 management tests on each. Ubuntu verified 190 documents and 94 diagrams; Windows was cancelled during later diagram rendering.
- 2026-12-15 — Implementation complete after review follow-ups and manual verification.
- 2026-12-15 — Converged on pass 3: all 41 tasks, 32 functional requirements, 8 success criteria and 38 acceptance scenarios checked; no remaining implementation gaps. Both application suites passed on Windows and Ubuntu at ef71458; 989 focused unit checks passed again. No application or tooling changes since that run.
- 2026-12-15 — review round 9: 1 applied, 0 rejected, 0 escalated; acknowledged the maintainer’s two-theme Narrator evidence (5464749) and completion of T027/T037 (5464749, a3c0d24) already recorded at the PR head; CI gates remain separate
- 2026-12-15 — review round 10: 0 applied, 0 rejected, 2 escalated
- 2026-12-15 — Review round 10 follow-up: T042 and T043 restore visible keyboard focus and reset activation coverage under FR-023 and FR-030. Earlier Narrator evidence remains specific to 07a98f6.
- 2026-12-15 — T042: Chromium in light and dark verified Tab focus, full outline clearance and hit testing at 320 px in both the page and nested panel while a hovered toast retained placement, lifetime and a single status update. No new speech check was performed.
- 2026-12-15 — T043: Tab and Enter on Reset prompt restored the initial text and byte count, cleared the error and live message, and preserved the other field in both themes. Local verification: 989 focused unit checks, Ruff and mypy passed. With extra local fixture startup time all 76 Chromium cases passed; fixture teardown reported a process cleanup error. Check the unmodified CI host before convergence.
- 2026-12-15 — review round 11: 2 applied, 0 rejected, 1 escalated; acknowledged existing T042 and T043 fixes (456dc0c, 53509e4); short nested scrollport focus follow-up awaits a maintainer decision
- 2026-12-16 — T042 follow-up: both light and dark at 320 px verified the entire control and outline above the hovered toast and inside an 80 px panel near the viewport bottom. Outer scrolling moved the panel, not focus. All 16 affected Chromium cases passed with the standard fixture and teardown; 989 unit cases, Ruff and mypy passed. The status checks do not establish new speech evidence.
- 2026-12-16 — Converged on pass 4: 43/43 tasks; no remaining implementation gaps across 32 requirements, 8 success criteria and 38 scenarios. Normal [CI on 53509e4](https://github.com/PerfectThymeTech/allegro/actions/runs/49667924950) passed 1,089 backend and 2,433 management tests plus 190 documents and 94 diagrams on both platforms before the short-panel follow-up. Dependency audits failed separately; this is not a green CI or merge claim.
- 2026-12-16 — review round 12: 1 applied, 0 rejected, 0 escalated; acknowledged the short-panel toast focus fix already at ee65a82 (FR-023/T042) after the maintainer confirmed the resolved thread
- 2026-12-16 — T044: #188 merged at ae4363a. Complete the approved second-merger handoff (FR-032, #124 FR-035–037) and recheck both sections; previous Narrator observations remain specific to 07a98f6.
- 2026-12-16 — T044: one fixture route, heading, style mount and theme toggle now serve both sections. Verified shared design symbols, card and estimate tiles, chips, clipboard Copy, card actions and area-local small Retry. Of 105 initial controls, display and Status Chromium cases, four exceeded the old 80-Tab traversal limit. Reused real keyboard navigation; all four and 15 related cases passed on rerun. Also passed 1,046 unit checks, strict mypy, Ruff and 200-document link validation. No new screen-reader results claimed.
- 2026-12-16 — Converged on pass 5: all 44 tasks complete. Rechecked both sides of FR-032 and the #124 handoff table after merging ae4363a. No remaining stand-ins or implementation gaps. The fixture registration, display icon catalogue, reviewed designs, dependencies and #124 artifacts match main; remote CI is separate.
