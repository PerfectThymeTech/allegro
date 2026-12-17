---
feature: 227-package-origin-guard
issue: 227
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
review_rounds: 4
updated: 2026-12-17
---

# Gate ledger: 227-package-origin-guard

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

- 2026-12-16 — clarify round 1: 3 question(s) posted
- 2026-12-16 — clarify round 1: 3 answered, 0 deferred (PR #235 comment 7777615611; clarification only)
- 2026-12-16 — clarify round 2: 2 question(s) posted (Q4 diagram, Q5 unrelated branch history)
- 2026-12-16 — clarify round 2: 2 answered, 0 deferred (PR #235 comment 7778595432; clarification only)
- 2026-12-16 — clarify passed after 2 round(s); fresh scan found no remaining questions
- 2026-12-16 — plan created or updated
- 2026-12-16 — tasks created or updated
- 2026-12-16 — analyze pass 1: 1 finding posted as Q6 (I1 HIGH: destination baseline versus missing ancestry); 20/20 requirements and criteria mapped, 0 accepted risks
- 2026-12-16 — analyze pass 1: I1 resolved by Q6 A (PR #235 comment 7779161768); FR-002 and T004/T006 aligned with the existing push contract. No implementation approval.
- 2026-12-16 — analyze passed after 2 passes; I1 resolved, 20/20 requirements and criteria covered, 0 accepted risks; waiting for approval
- 2026-12-16 — approved for implementation by @marvinbuss (Q7, PR #235 comment 7780405372)
- 2026-12-16 — implement session: T001 (Phase 1: Setup)
- 2026-12-16 — paused after T001: Phase 1: Setup done
- 2026-12-16 — resumed: T002 shared publication regression tests
- 2026-12-16 — implement session: T002–T003 (Phase 2: Shared checks)
- 2026-12-16 — T002 before T003: 15 new publication regressions failed as expected; 5 existing fixture tests passed
- 2026-12-16 — T003: 669 tools tests passed on Linux, 4 opt-in image tests skipped; full local history, branch range, unchanged all-ref scan and draft gates passed
- 2026-12-16 — paused after T003: Phase 2: Shared checks done
- 2026-12-16 — resumed: T004 local publication regressions
- 2026-12-16 — implement session: T004–T008 (Phase 3: Stop publication before the first push)
- 2026-12-16 — T004–T008: 693 tools tests passed on Linux (4 opt-in image tests skipped); draft gates, pins, Markdown links, full local refs, first-push and base ranges passed. CodeQL: no alerts. Fixed Windows read-only object fixtures; Windows CI validation pending.
- 2026-12-16 — Session-start install and verify ran in the active redirected directory; clean git hook run checks passed and trailer bytes were unchanged. Real hosted checkpoint invocation still needs T021 evidence. Existing frontend audit findings remain outside this phase.
- 2026-12-16 — paused after T008: Phase 3: Stop publication before the first push done
- 2026-12-16 — resumed: T009 in-flight lock isolation regressions
- 2026-12-16 — implement session: T009–T013 (Phase 4: US2 — Isolate lock writers)
- 2026-12-16 — T009–T013: Windows and Ubuntu tooling regressions (including overlapping writers, failure, interruption and concurrent edits) and real frontend preparation passed on d38c393 in [run 49887766689](https://github.com/PerfectThymeTech/allegro/actions/runs/49887766689). The independent Linux image audit still reports frontend_vulnerabilities_detected; no dependency pins or audit rules changed.
- 2026-12-16 — Linux: 705 tools tests passed (4 opt-in skips); quick and full application suites, npm fallback export, direct smoke and nested editor relay passed. Reviewed locks unchanged; Markdown structure and links passed. Final hosted checkpoint and full CI evidence remain T021.
- 2026-12-16 — paused after T013: Phase 4: US2 — Isolate lock writers done
- 2026-12-16 — resumed: T014 complete candidate history regressions
- 2026-12-16 — implement session: T014–T017 (Phase 5: US3 — Require complete candidate history)
- 2026-12-16 — T014–T017: 11 Git and 3 workflow cases failed before implementation. After integration, 225 focused tests passed; Linux tools: 720 passed, 4 opt-in image skips. Complete local refs, index, outbound ranges, pinned actionlint, ShellCheck, pins and draft gates passed. CodeQL: no Python or Actions alerts.
- 2026-12-16 — Project checks requires candidate-history in addition to all four application jobs. Preserved the four independent required contexts and native renderer steps for #236/#237. Offline dispatch and aggregation exercises rejected stale, ambiguous, missing and non-success outcomes. No dependency or benchmark changes.
- 2026-12-16 — Hosted evidence: SDD gates passed for 14cd7f4. Verify the latest draft candidate and aggregate, Windows, dispatch and independent all-ref report, ready, merge-group, main and actual agent checkpoint execution at T021. Prior run 49891569831 failed the independent frontend dependency audit.
- 2026-12-16 — paused after T017: Phase 5: US3 — Require complete candidate history done
- 2026-12-16 — resumed: T018 fixture-only recovery rehearsal
- 2026-12-16 — implement session: T018–T020 (Phase 6: US4 — Explain checks and recovery)
- 2026-12-16 — T018–T020: rehearsal used local fixtures only. Reverted history failed, a matching replacement passed fresh complete, index, outbound and candidate checks; verified mismatch, same-tree drift and original SHA inventory. The diagnostic link failed before T019 and passed afterward. No published history repair.
- 2026-12-16 — Phase 6 Linux: 247 focused tests passed; tools 722 passed, 4 opt-in image skips. Links and structure passed for 210 documents and 101 diagrams, including an exact match to the approved flow. Local render blocked by missing prepared Chromium. Effective hooks and complete local guard passed. Workflows unchanged; reviewed locks match main after base sync 96d4e0b (#245).
- 2026-12-16 — Hosted run 49916421163 (1153fa4): draft candidate passed, both native tooling and app test steps passed. Windows cancelled during rendering; Ubuntu and images failed the frontend audit before the base sync. T021 still needs current candidate, aggregate, audit and native evidence, ready, dispatch/all-ref, merge group, main and actual hosted checkpoint hook invocation. No extra dispatch.
- 2026-12-16 — paused after T020: Phase 6: US4 — Explain checks and recovery done
- 2026-12-16 — resumed: T021 cross-platform publication evidence at 7233d50
- 2026-12-16 — implement session: T021 (Phase 7: Cross-cutting verification)
- 2026-12-16 — T021: observed both active publication hooks under Git at the real 0e2c922 progress checkpoint. At 7233d50, run 49927559246 passed both native jobs (including rendering and audit), images, Terraform and draft candidate. Clean detached all-ref check matched all 22 advertised heads, no tags. No hosted dispatch. Six reviewed files unchanged. See quickstart.md.
- 2026-12-16 — Required CI remains blocked: the in-process journey reported WebSocketDisconnect on 7233d50, despite four passing local runs. Replaying Project checks rejected those outcomes. Do not infer a green hosted aggregate or merge readiness.
- 2026-12-16 — implementation complete
- 2026-12-16 — Convergence pass 1: 15 FR, 5 SC, 15 scenarios, 9 edge cases, 4 plan decisions and all 21 tasks checked. Appended T022 for the required hosted journey failure (Constitution IX) and T023 for all-ref merge-only and binary coverage (FR-010, SC-005). The complete-object preflight does not extend the text-diff search.
- 2026-12-16 — paused in converge after pass 1: Phase 7 done; T022–T023 start in a fresh session
- 2026-12-17 — resumed: T022–T023, Phase 8 after convergence pass 1
- 2026-12-17 — T022: [Hosted verification](quickstart.md#verification-at-717c1cf-2026-12-17) passed the in-process journey and mandatory Project checks on 717c1cf (run 49936093562). No application or check changes. Maintainers still need fresh CI and independent review on the final head.
- 2026-12-17 — implement session: T022–T023 (Phase 8: Convergence)
- 2026-12-17 — T023 (FR-004, FR-010, SC-005): both new fixtures erroneously returned success before the fix. The complete report now fails on merge-only text and binary side history with clean tips; the isolated candidate passes. Linux: 276 focused tests passed; ci.py check passed (760 passed, 4 skipped). Local complete scan passed with all 20 advertised refs matching before and after. No dispatch; reviewed locks unchanged.
- 2026-12-17 — implementation complete
- 2026-12-17 — Convergence pass 2: 15 FR, 5 SC, 15 scenarios, 9 edge cases, 4 plan decisions, 17 active principles and 23 tasks checked. No gaps. At c6fad86 the Linux locked checks, quick suites, in-process journey, complete history and lock comparison passed. [Hosted evidence](quickstart.md#verification-at-717c1cf-2026-12-17) covers the earlier head only. Maintainers must confirm final CI and independent reviews before merge; no hosted dispatch was requested.
- 2026-12-17 — converged after 2 pass(es); tests green
- 2026-12-17 — review round 1: 2 applied, 0 rejected, 4 escalated
- 2026-12-17 — Review evidence: staged binary and two candidate-base fixtures failed before their fixes. Afterward, 68 publication tests and 9 focused static tests passed; Ruff and edited-document link checks passed. Workflow and native jobs remain for hosted CI.
- 2026-12-17 — review round 2: 1 applied, 0 rejected, 0 escalated
- 2026-12-17 — Review evidence (FR-004, T016/T023): eight recovery-link cases failed before the fix; all 68 publication tests and eight focused static tests passed after it. Ruff and edited-document link checks passed. Range diagnostics retain the introducing SHA, and full-history matches now link recovery without a SHA.
- 2026-12-17 — PR #235 review fixes under approved T009–T012, T017–T019 and T023. Decisions [history](https://github.com/PerfectThymeTech/allegro/pull/235#discussion_r4959838940), [ownership](https://github.com/PerfectThymeTech/allegro/pull/235#discussion_r4959839005), [output](https://github.com/PerfectThymeTech/allegro/pull/235#discussion_r4959838916), [handoff](https://github.com/PerfectThymeTech/allegro/pull/235#discussion_r4959839163) and [recovery](https://github.com/PerfectThymeTech/allegro/pull/235#pullrequestreview-6384148205). c8f15979 retained #253; c023295d removed pre-scan sync after the isolated lock fixture failed on json5. 2c141663 covers parent-first exit, timeout, interruption, split output, raw privacy markers and a real failed synthetic build through both collector scans. e7517685 locates affected refs and the first introduction from the fixed diagnostic.
- 2026-12-17 — Convergence pass 3 at 167fddc6: 15 FR, 5 SC, 15 scenarios, 9 edge cases, 4 plan decisions, 17 active principles and 23 tasks checked; no new implementation tasks. Focused pytest: Windows 144 passed, 3 platform skips (symlinks and chmod); Linux 147 passed. Ruff, pins, module checks, edited-file secrets and whitespace, 230 document link/structure checks and isolated complete history passed. No uploads, live tests or hosted dispatch. Full application CI and independent reviews remain required.
- 2026-12-17 — Publication evidence: isolated GitHub merge c06e48b7 for e7517685 passed candidate; separate fresh all-ref checkout passed check --require-complete (17/17 advertised heads and tags, no drift). The shared developer checkout correctly rejected unrelated local-only histories. The documented Git Bash probe located 75b15452 on four unadvertised tips and passed for 167fddc6. No existing refs were removed or rewritten.
- 2026-12-17 — converged after 3 pass(es); focused tests green
- 2026-12-17 — review round 3: 0 applied, 0 rejected, 6 escalated
- 2026-12-17 — Review round 3: the four decided threads cite landed fixes 2c14166, c023295 and e751768, but stay open as handoffs: local uv sync and pytest were denied and Project checks was pending at 503f4fd. Two new findings were escalated: pytest failure diagnostics (ci.py:548) and nested POSIX process-group ownership (ci.py:502).
- 2026-12-17 — Convergence pass 4 at 8c81bfd: same 15 FR, 5 SC, 15 scenarios, 9 edge cases, 4 decisions, 17 active principles and 23 tasks; no new implementation gaps. [Nested ownership](https://github.com/PerfectThymeTech/allegro/pull/235#discussion_r4960241616) under T012: Linux worker survived an outer timeout before 0def383f. A dedicated outer session now includes separate nested groups, and owns their disposable directories. [Relay event](https://github.com/PerfectThymeTech/allegro/pull/235#discussion_r4960469638) restored by 8c81bfd without raw details. No change to pytest disclosure pending the separate maintainer decision.
- 2026-12-17 — Converged after 4 passes; focused tests green. Linux 148 passed; Windows repeated the changed host, collector and generation cases (58 passed, 2 symlink skips), including nested worker termination before disposal and split event filtering. Ruff, module reachability, action pins, whitespace, offline secret checks and documentation structure passed. Hosted checks, independent reviews and thread dispositions remain separate.
- 2026-12-17 — Convergence pass 5 at 1ec54563: [pytest summary decision](https://github.com/PerfectThymeTech/allegro/pull/235#discussion_r4960681879) applied within FR-004, T009 and T012. The real parameterized failure initially produced no usable summary. Now at most eight records survive: indexed management test path and function, failed outcome and recognized exception class only. Unknown or unindexed names, raw output, tracebacks, parameter IDs and assertion text are excluded. No change to upload or activation policy.
- 2026-12-17 — Converged after 5 passes: no remaining work against the approved 15 FR, 5 SC, 15 scenarios, 9 edge cases, 4 decisions, 17 active principles and 23 tasks. Same focused selection at 1ec54563: Linux 150 passed; Windows 147 passed, 3 platform skips (one chmod and two symlink cases), including real failed subprocess, hostile fields, row bounds and nested timeout. Ruff, action pins, modules, edited-file whitespace and offline secret checks, document links and isolated complete history passed. Fresh hosted CI, review and triage remain separate.
- 2026-12-17 — review round 4: 6 applied, 0 rejected, 0 escalated
- 2026-12-17 — Review round 4: six maintainer triage: apply/instruction decisions verified on existing fixes at 7b18c1a7 (2c14166, c023295, e751768, 0def383, 8c81bfd, 1ec5456); no new code. Hosted Foundation CI run 50036114693 tested merge 25ead28a, whose tree equals 7b18c1a7: Native checks (ci.py check runs pytest code/tools/tests), Candidate package history and Project checks passed. Local pytest was denied in the triage runner. No hosted Windows result is claimed.
