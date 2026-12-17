---
feature: 113-fix-int-copy-runbook
issue: 113
awaiting: agent
clarify: passed
clarify_rounds: 2
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 5
converge_gap_passes: 0
review_rounds: 9
updated: 2026-12-16
---

# Gate ledger: 113-fix-int-copy-runbook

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

- 2026-12-14 — spec created from issue #113 (bug; restores FR-010 of specs/098-fix-image-publish-path)
- 2026-12-14 — clarify round 1: 3 question(s) posted
- 2026-12-14 — clarify round 1: 3 answered, 0 deferred (@marvinbuss, PR comment 7717757285: Q1 A, Q2 A, Q3 A)
- 2026-12-14 — clarify round 2: 1 question(s) posted
- 2026-12-14 — clarify round 2: 1 answered, 0 deferred (@marvinbuss, PR comment 7717977436: Q1 A)
- 2026-12-14 — clarify passed after 2 round(s); fresh scan found no remaining questions
- 2026-12-14 — paused after clarify: the maintainer asked to stop before planning (PR comment 7717977436)
- 2026-12-15 — resumed: plan after maintainer request (PR comment 7719204387)
- 2026-12-15 — plan created or updated
- 2026-12-15 — tasks created or updated
- 2026-12-15 — analyze passed after 1 pass(es); waiting for approval
- 2026-12-15 — approved for implementation by @marvinbuss (PR #190 comment 7727584682, revision 8a3b00d)
- 2026-12-15 — implement session: T001 (Phase 1: Setup — reproduce the reported bug)
- 2026-12-15 — paused after T001: Phase 1 done
- 2026-12-15 — resumed: T002 (PR #190 comment 7727776906)
- 2026-12-15 — implement session: T002 (Phase 2: Foundation — protect the existing copy behavior)
- 2026-12-15 — paused after T002: Phase 2 done
- 2026-12-15 — resumed: T003 (PR #190 comment 7727900605)
- 2026-12-15 — implement session: T003–T005 (Phase 3: US1 — mirror and public commands (P1))
- 2026-12-15 — paused after T005: Phase 3 done
- 2026-12-15 — resumed: T006 (PR #190 comment 7728309162)
- 2026-12-15 — implement session: T006–T007 (Phase 4: US2 — temporary sign-in (P1))
- 2026-12-15 — paused after T007: Phase 4 done
- 2026-12-15 — resumed: T008 (PR #190 comment 7728679140)
- 2026-12-15 — implement session: T008–T009 (Phase 5: US3 — fail before lookup (P2))
- 2026-12-15 — paused after T009: Phase 5 done
- 2026-12-15 — resumed: T010 (PR #190 comment 7728876694)
- 2026-12-15 — implement session: T010–T012 (Phase 6: US4 — anonymous checks and rollback (P2))
- 2026-12-15 — paused after T012: Phase 6 done
- 2026-12-15 — resumed: T013 (PR #190 comment 7729097709)
- 2026-12-15 — implement session: T013–T014 (Phase 7: Cross-cutting verification)
- 2026-12-15 — T013 (SC-002–SC-005): 215 tests passed, including 42 copy and 11 runbook checks. Both help paths matched; four Python locks unchanged. Ruff, strict modules, copy-script mypy and 190 documents (91 diagrams rendered) passed. Full scripts mypy: same 22 errors in 10 files as main (9a8c1f7).
- 2026-12-15 — T014: awaiting maintainer confirmation of SC-001 on PR #190. No workstation result through comment 7729097709; implementation question Q1 open.
- 2026-12-15 — T014, round 1 Q1: [maintainer report](https://github.com/PerfectThymeTech/allegro/pull/190#issuecomment-7735960018) at 74567bb — GHCR denied Windows sign-in before preview. SC-001 remains unverified; awaiting a successful read-only recheck (round 2 Q1).
- 2026-12-15 — T014, round 2 Q1: [maintainer report](https://github.com/PerfectThymeTech/allegro/pull/190#issuecomment-7742635528) at 09da4c7 — signed-in preview passed with two skips and cleanup succeeded. Shared engine had cached images; no anonymous pulls attempted. SC-001 step 3 remains open pending both clean-engine digest matches (round 3 Q1).
- 2026-12-15 — implement session: T014 (Phase 7: Cross-cutting verification)
- 2026-12-15 — T014, round 3 Q1: [@marvinbuss confirmed SC-001](https://github.com/PerfectThymeTech/allegro/pull/190#issuecomment-7743459075). Both anonymous pulls on a separate clean engine matched the signed preview source digests; context restored and temporary configuration removed. With mirror preparation and two preview skips, read-only verification passed without --apply.
- 2026-12-15 — implementation complete
- 2026-12-15 — Convergence verification: 661 tools tests passed (4 opt-in management image tests skipped), Ruff lint and format, strict module checks, copy-script mypy, four offline lock checks and both CLI help paths passed. Verified 190 documents and rendered 91 diagrams. No gaps or additional tasks.
- 2026-12-15 — converged after 1 pass(es); tests green
- 2026-12-15 — review round 1: 2 applied, 0 rejected, 0 escalated. Direct remediation of #190 threads 4934106422 and 4934230139: default profiles need no existing directory; Buildx and Linux tmpfs checks are signed-only. Both shell recipes checked statically, without rerunning SC-001.
- 2026-12-15 — converged after 2 pass(es); 14 static runbook checks, 42 mocked CLI tests and focused Ruff checks passed. Static validation covered 190 documents; no Markdown commands executed.
- 2026-12-15 — review round 2: 1 applied (already fixed by the maintainer in df2fae3aab), 0 rejected, 0 escalated. Acknowledged maintainer decision on already-resolved PR #190 thread 4934230139; no runbook changes in this round.
- 2026-12-16 — review round 3: 1 applied, 0 rejected, 0 escalated. The PowerShell recipe now preserves named contexts that differ from default only in case (FR-003, FR-006). The regression failed before the fix; all 56 scoped tools tests passed afterward.
- 2026-12-16 — review round 4: 0 applied, 0 rejected, 1 escalated
- 2026-12-16 — Maintainer-directed follow-up to review round 4 (PR #190 thread 4939093246, FR-003/006): disable nocasematch only inside the Bash subshell. Default stays a named context and endpoint comparisons remain exact. Static regression failed before the fix; an independent Bash fixture confirmed caller settings survive.
- 2026-12-16 — Converged after 3 passes; 15 static runbook checks, 42 mocked CLI tests, Ruff and static checks for 190 documents passed on the synchronized branch. No live registry exercise.
- 2026-12-16 — review round 5: 1 applied, 0 rejected, 0 escalated. Acknowledged the maintainer fix in d7d3843160 for already-resolved PR #190 thread 4939093246 (FR-003, FR-006); no runbook changes in this round.
- 2026-12-16 — review round 6: 0 applied, 0 rejected, 1 escalated. Docker configuration warnings with exit status zero (PR #190 thread 4942672813, FR-003 and FR-006); triage round limit reached, awaiting maintainer decision.
- 2026-12-16 — Maintainer-directed follow-up to review round 6 (PR #190 thread 4942672813, FR-003/006): PowerShell and Bash stop on any stderr from original and isolated context checks or anonymous pulls, even at exit zero. Both guards use the owned session directory and leave stdout separate. No sign-in or registry exercise.
- 2026-12-16 — Converged after 4 passes. Four static regressions failed before correction. All 64 scoped tests passed; independent fake CLI cases passed in both shells for context and endpoint warnings before work, runtime warning before management, management warning and clean digest output. Ruff and 190 static document checks passed.
- 2026-12-16 — review round 7: 1 applied (already fixed by the maintainer in 33f2b5e426), 0 rejected, 0 escalated. Acknowledged the decision on already-resolved PR #190 thread 4942672813 (FR-003, FR-006); no runbook changes in this round.
- 2026-12-16 — review round 8: 0 applied, 0 rejected, 1 escalated. Signed Buildx check can reach the username prompt after a zero-exit warning or missing version output (PR #190 thread 4944810153; FR-003, FR-004); triage round limit reached.
- 2026-12-16 — Maintainer-directed follow-up to review round 8 (PR #190 thread 4944810153, FR-003/004): both signed Buildx probes use the checked Docker path and require nonblank stdout before the username prompt. Anonymous work remains independent of Buildx.
- 2026-12-16 — Converged after 5 passes. Five static checks failed before correction. All 69 focused tests, Ruff and 190 static document checks passed. Offline Bash and PowerShell fixtures blocked nonzero exits, warnings on exit zero, empty and whitespace-only output before prompt/login; only a clean version reached both markers. No live Docker or registry access.
- 2026-12-16 — review round 9: 1 applied (already fixed by the maintainer in d8157c8b08), 0 rejected, 0 escalated. Acknowledged the decision on already-resolved PR #190 thread 4944810153 (FR-003, FR-004); no runbook changes in this round.
