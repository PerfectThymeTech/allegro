---
feature: 104-fix-images-running-check
issue: 104
awaiting: agent
clarify: passed
clarify_rounds: 2
plan: done
tasks: done
analyze: passed
analyze_passes: 3
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 6
converge_gap_passes: 0
review_rounds: 16
updated: 2026-12-17
---

# Gate ledger: 104-fix-images-running-check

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

- 2026-12-15 — spec created from issue #104; restores FR-028 and FR-037 of specs/004-int-environment-setup
- 2026-12-15 — clarify round 1: 3 question(s) posted
- 2026-12-15 — clarify round 1: 3 answered, 0 deferred
- 2026-12-15 — clarify round 2: 1 question(s) posted
- 2026-12-15 — clarify round 2: 1 answered, 0 deferred
- 2026-12-15 — clarify passed after 2 round(s); fresh scan found no remaining questions
- 2026-12-15 — paused after clarify: the maintainer asked to stop before planning
- 2026-12-15 — resumed: plan image verification and regression tests
- 2026-12-15 — plan created or updated
- 2026-12-15 — tasks created or updated
- 2026-12-15 — analyze pass 1: 1 finding(s) posted as questions
- 2026-12-15 — analyze pass 1 C1: @marvinbuss chose Q1 B (PR #195 comment 7742596572); T015 reworded to require evidence before merge, not before T010. Analysis reopened; no Azure evidence or approval supplied.
- 2026-12-15 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-15 — approved for implementation by @marvinbuss
- 2026-12-15 — implement session: T001 (Phase 1: Setup — reproduce both false passes)
- 2026-12-15 — T001 baseline (a0ae993): the unchanged checker returned pass for both the wrong repository and the older serving image. Both new tests failed as expected; all 49 existing checker tests passed.
- 2026-12-15 — paused after T001: Phase 1 done
- 2026-12-15 — resumed: T002
- 2026-12-15 — implement session: T002–T003 (Phase 2: Foundation — establish the regression baseline)
- 2026-12-15 — T003 baseline (9acc405): all nine image regressions expected fail but got pass, including wrong host, both digest repository mismatches, inactive and unhealthy recipients, a 1% stale split and no traffic. The other 50 checker tests passed. Traffic weights are simulated, not T015 evidence.
- 2026-12-15 — paused after T003: Phase 2 done
- 2026-12-15 — resumed: T004
- 2026-12-15 — implement session: T004–T006 (Phase 3: US1 — reject a wrong configured reference)
- 2026-12-15 — US1 verified (effeee5): 79 checker and 55 Terraform delivery cases passed. Six serving cases still return pass incorrectly: wrong digest repository, stale 100% and 1% traffic, inactive and unhealthy recipients, and no traffic. These remain enabled for US2.
- 2026-12-15 — paused after T006: Phase 3 done
- 2026-12-15 — resumed: T007
- 2026-12-15 — implement session: T007–T012 (Phase 4: US2 — verify every serving revision)
- 2026-12-15 — T007–T012: 44 new red cases before implementation. Bounded revision reads, per-recipient evidence and shared deadline implemented; checker and Terraform delivery suites 189 passed, Ruff clean. Fake ARM only; T015 compatibility evidence still required.
- 2026-12-15 — paused after T012: Phase 4 done
- 2026-12-15 — resumed: T013
- 2026-12-15 — implement session: T013–T014 (Phase 5: US3 — replace manual inspection with report evidence)
- 2026-12-15 — T013–T014: runbook and environment guide use the job summary for every served reference. Verified 86 focused checker tests and headings/links in 12 documents. T015 and authorized Single-mode evidence remain outstanding.
- 2026-12-15 — paused after T014: Phase 5 done
- 2026-12-15 — resumed: T015
- 2026-12-15 — implement session: T015 (Phase 6: Cross-cutting verification)
- 2026-12-15 — T015 offline verification at 8c926e2: all nine false passes from 9acc405 now fail as required (wrong host/repository, digest, stale split, inactive/unhealthy and no traffic). All 85 images-running and 189 checker/delivery tests passed. The simulated report supplies both served references and preserves failed-pull reasons. The unchanged deployment workflow publishes the JSON and propagates the exit status.
- 2026-12-15 — T015: ci.py check passed on rerun without concurrent edits (728 passed, 4 opt-in management container tests skipped); verify_docs.py verified 190 documents and rendered 91 Mermaid diagrams.
- 2026-12-15 — T015 blocked: implement Q1 requests authorized read-only Single-mode trafficWeight evidence. No Azure access or deployment performed. Leave T015 unchecked and do not start convergence until the evidence is verified.
- 2026-12-15 — T015 Q1 (PR #195 comment 7750973110): serving trafficWeight was present as integer 100 in both stable Single observations. Neither complete 2024-03-01 list returned historical revisions; historical presence and values remain unverified, not zero. Inconclusive: T015 and merge remain blocked pending round 2 evidence.
- 2026-12-15 — Implementation Q1 round 2 answered by @marvinbuss (PR #195 comment 7751181793). Supersedes the historical evidence block: accept the two serving observations only; historical weights remain unverified. Revising the spec and T015 reopens clarification and all later gates, including fresh approval.
- 2026-12-15 — Clarify re-scan after the explicit Q1 decision: no new questions after the two prior rounds; 16/16 requirements checklist items still pass. The deployment maintainer owns the pending one-time follow-up, separate from routine verification.
- 2026-12-15 — Plan updated: retain all runtime and deployment checks. T015 pairs accepted serving evidence with automated historical cases and a pending runbook follow-up. No contract or data-model change.
- 2026-12-15 — Tasks updated: revised T015 pre-merge criteria per comment 7751181793. T001–T014 unchanged. Repeat analysis and obtain fresh approval before completing T015 or starting convergence.
- 2026-12-15 — Analyze passed after 3 passes; 13/13 requirements and outcomes mapped, no unresolved findings or accepted risks, 16/16 checklist items checked. Awaiting fresh approval for the revised design at 37cb91b; T015 and convergence remain pending.
- 2026-12-15 — Revalidation before fresh approval: 85 image and 189 checker/delivery tests passed, including historical zero, missing and invalid weights. Report tests match the routine runbook; deployment workflow unchanged. ci.py check: 728 passed, 4 skipped. verify_docs.py: 190 documents and 91 diagrams passed. No Azure access or deployment; historical observation pending.
- 2026-12-15 — Approved for implementation by @marvinbuss at 5e3ba4c (PR #195 comment 7751933693, analysis pass 3; 16/16 checklist items checked). Resume T015 and convergence; live historical weights remain pending. No Azure changes, deployment or merge.
- 2026-12-15 — Implement session: T015 (Phase 6: Cross-cutting verification) under revised approval.
- 2026-12-15 — T015: all nine false passes at 9acc405 now fail as required. 85 image tests and 189 checker/delivery tests passed, including explicit zero, missing and invalid weights. The simulated report lists both serving references and preserves ImagePullBackOff on stale traffic. The unchanged deployment workflow publishes JSON and returns the checker exit status.
- 2026-12-15 — T015: ci.py check passed (728 passed, 4 opt-in skips); verify_docs.py passed (190 documents, 91 diagrams). Accepted serving weights: integer 100 on each of two stable Single apps. No historical rows: live historical weights remain unverified; the deployment maintainer’s one-time runbook follow-up is pending.
- 2026-12-15 — Implementation complete. Separate CI blocker: Foundation CI run 49660114097 on 5e3ba4c failed the frontend dependency audit for minimatch and semver in the unchanged management lockfile.
- 2026-12-15 — Converged after 1 pass; offline tests and linters green (728 passed, 4 opt-in skips). No gaps across 9 requirements, 4 success criteria, 16 scenarios, 4 design decisions and 15 tasks. No tasks appended. Green CI and independent reviews remain required before merge.
- 2026-12-16 — review round 1: 3 applied, 0 rejected, 1 escalated
- 2026-12-16 — review round 2: 2 applied, 0 rejected, 0 escalated
- 2026-12-16 — Review round 2 verification: all four new fake ARM cases failed before the fixes; 198 checker and delivery tests passed afterward. Offline tools suite: 736 passed, 5 skipped.
- 2026-12-16 — review round 3: 2 applied, 0 rejected, 0 escalated
- 2026-12-16 — Review round 3 verification: both conflicting-image cases failed before the fix; all 201 checker and delivery tests passed afterward. Ruff, strict module checks and documentation headings and links passed. The maintainer already updated the PR description.
- 2026-12-16 — review round 4: 0 applied, 0 rejected, 3 escalated
- 2026-12-16 — review round 5: 0 applied, 0 rejected, 1 escalated
- 2026-12-16 — review round 6: 1 applied, 0 rejected, 0 escalated
- 2026-12-16 — review round 7: 3 applied, 0 rejected, 0 escalated; verified maintainer fixes already at the PR head (72a5e98, 203ffeb, 6744b05). All 160 offline checker tests passed.
- 2026-12-16 — Review fixes (FR-004, FR-005): 3 reason cases, 2 configured-reference cases and 7 malformed named-image cases failed before their fixes. All 215 checker and delivery tests now pass, including omitted fields, conflicting references, bounded reads and no extra waits.
- 2026-12-16 — Converged after 2 passes; no new tasks. Offline tools: 752 passed, 5 Docker-dependent skips, one timeout passed in isolation. Ruff, strict modules, application types, 76 Terraform tests and 190 document link/heading checks passed. The all-refs publication guard found unrelated local history; it passed on a clean single-branch clone at 6744b05. No live operations.
- 2026-12-16 — review round 8: 0 applied, 0 rejected, 2 escalated (triage round limit reached)
- 2026-12-16 — FR-004 review fixes: d542632 retains a safe list reason when a named read establishes failure without a recognized reason; 52d79bf labels the template configured when the recipient image is unreadable. Two cases per fix failed before implementation. Named reason priority, read bounds, redaction and immediate failures verified.
- 2026-12-16 — Converged after 3 passes; no new tasks. All 220 checker/delivery tests passed. Offline tools: 757 passed, 5 Docker-dependent skips, one unrelated failure-gate timeout passed in isolation. Ruff, strict modules, secret and whitespace hooks, and headings and links in 190 documents passed. No live Azure operations.
- 2026-12-16 — review round 9: 2 applied, 0 rejected, 0 escalated; acknowledged maintainer fixes d542632ba and 52d79bf70 already at the PR head for both resolved FR-004 threads
- 2026-12-16 — review round 10: 0 applied, 0 rejected, 1 escalated (triage round limit reached)
- 2026-12-16 — FR-004 review root 4946403651 (af7f20a): stale and matching named-image cases failed before the fix. With a malformed list template all three cases fail immediately with revisions_unreadable, one named GET and no sleep. Only the stale reference adds image_mismatch; an invalid named reference is redacted and falls back to configured.
- 2026-12-16 — Converged after 4 passes; no new tasks. All 223 checker and delivery tests passed. Offline tools: 760 passed, 5 Docker-dependent skips, one management timeout passed in isolation. Ruff, strict modules, offline secrets and headings and links in 190 documents passed.
- 2026-12-16 — review round 11: 1 applied, 0 rejected, 0 escalated; acknowledged maintainer fix af7f20a08c already at the PR head for resolved FR-004 thread 4946403651
- 2026-12-16 — review round 12: 0 applied, 0 rejected, 1 escalated (triage round limit reached)
- 2026-12-16 — FR-004 review root 4947332661 (9cc8465): four independent named-read regressions lost the safe newest reason before the fix. A timeout, missing revision, empty response or unrecognized detail now keeps ImagePullBackOff from a validated zero-weight row. A recognized named reason takes precedence. Zero weight never selects a recipient; healthy traffic passes, no traffic fails immediately and stale traffic waits only the remaining window.
- 2026-12-16 — Converged after 5 passes; no new tasks. All 126 images-running and 230 checker/delivery cases passed. Offline tools: 768 passed, 5 Docker-dependent skips. Checker mypy, Ruff, strict modules, offline secrets, whitespace and headings and links in 190 documents passed. No live operations.
- 2026-12-16 — review round 13: 1 applied, 0 rejected, 0 escalated; acknowledged maintainer fix 9cc8465dd8 already at the PR head for resolved FR-004 thread 4947332661 (126 images-running tests passed)
- 2026-12-16 — review round 14: 0 applied, 0 rejected, 1 escalated (triage round limit reached)
- 2026-12-16 — review round 15: 1 applied, 0 rejected, 0 escalated
- 2026-12-16 — FR-004 review thread 4950850033: two fake ARM cases failed before retaining safe list states (named timeout and unrecognized detail). All 233 checker and delivery tests passed afterward, including reason precedence, redaction, unchanged recipient selection and bounded retries.
- 2026-12-17 — review round 16: 1 applied, 0 rejected, 0 escalated; verified maintainer fix 25c0b9a9d9cf for resolved FR-005 thread 4954978538 (181 offline checker tests passed)
- 2026-12-17 — Integrated main e0cac8a3 in 06b170f4. The image runbook keeps the completed copy, preview-only checks, anonymous pulls and digest verification, plus recording every served reference. The approved scope, evidence deadlines and controls are unchanged.
- 2026-12-17 — FR-005 [maintainer decision](https://github.com/PerfectThymeTech/allegro/pull/195#discussion_r4955135262), root 4954978538: 25c0b9a9 fixes shared app reads. Before the fix the CLI timeout and OS error aborted run_checks and malformed JSON lost the app detail. All three now produce a complete redacted failure report with app_unreadable, evaluate management and preserve the shared deadline.
- 2026-12-17 — Converged after 6 passes; no new tasks. 236 checker/delivery cases passed, plus 69 copy/runbook cases. Offline tools: 809 passed, 5 Docker-dependent skips; one unrelated failure-gate timeout passed in isolation. Checker mypy, Ruff, strict modules, whitespace, offline secrets and headings and links in 220 documents passed. No live operations.
