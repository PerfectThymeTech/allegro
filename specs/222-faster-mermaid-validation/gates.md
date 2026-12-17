---
feature: 222-faster-mermaid-validation
issue: 222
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
converge_passes: 2
converge_gap_passes: 1
review_rounds: 1
updated: 2026-12-17
---

# Gate ledger: 222-faster-mermaid-validation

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

- 2026-12-16 — spec created from issue #222; three NEEDS CLARIFICATION markers (FR-009 render isolation, FR-013 where limited feedback may run, FR-016 existing path) go to the clarify loop
- 2026-12-16 — clarify round 1: 5 question(s) posted
- 2026-12-16 — clarify round 1: 5 answered, 0 deferred; @marvinbuss chose A for Q1–Q5 in PR #237 comment 7778316920. Clarification only, not implementation approval.
- 2026-12-16 — clarify round 2: 1 question posted on applying SC-003 to cold and warm runs (FR-015–016).
- 2026-12-16 — clarify round 2: 1 answered, 0 deferred; @marvinbuss chose A in PR #237 comment 7778730362. Both states require parity and lower median and p95 per platform; no pooling. Not implementation approval.
- 2026-12-16 — clarify passed after 2 rounds; six human answers integrated, 16/16 checklist items pass, fresh scan found no remaining questions
- 2026-12-16 — plan created with research, data model, validation contract and quickstart; four separate benchmark comparisons required
- 2026-12-16 — tasks created: 24 unchecked tasks in eight phases covering five user stories
- 2026-12-16 — analyze pass 1: 1 finding posted as a question (I1 HIGH: pre-adoption cache-transfer measurement). All 28 requirements and success criteria and 8 model fields mapped to 24 tasks; no risks accepted; approval pending.
- 2026-12-16 — analyze pass 1: @marvinbuss chose A for I1 at 8e2153a (PR #237 comment 7780365913). Updated the plan, contract and quickstart for the temporary manual job; reopened tasks and analysis. No implementation or dispatch authorized.
- 2026-12-16 — tasks T012 and T017–T019 reconciled with the benchmark design; all 24 remain unchecked. Repeat analysis before requesting approval.
- 2026-12-16 — analyze passed after 2 passes; I1 resolved by ca314a3. No open findings or accepted risks; 28/28 requirements and criteria, 8/8 constrained fields covered, 16/16 checklist items complete. Waiting for implementation approval; benchmark dispatch remains separate.
- 2026-12-16 — approved for implementation by @marvinbuss (PR #237 comment 7786739872, revision 4022d7b); T018 benchmark dispatch not authorized.
- 2026-12-16 — implement session: T001 (Phase 1: Setup)
- 2026-12-16 — paused after T001: Phase 1: Setup done
- 2026-12-16 — resumed: T002 after phase 1 (PR #237 comment 7788240832). Keep full validation; coordinate later Foundation CI work with #235 (package origins) and #236 (delivery checks). No benchmark dispatch authorized.
- 2026-12-16 — implement session: T002–T003 (Phase 2: Foundational prerequisites)
- 2026-12-16 — T002–T003: 160 tests passed; full local validation checked 210 documents and rendered all 100 diagrams in discovery order. Foundation CI unchanged; recheck #235 and #236 before workflow work.
- 2026-12-16 — paused after T003: Phase 2: Foundational prerequisites done
- 2026-12-16 — resumed: T004 after phase 2 (PR #237 comment 7789564430). Checked #235 and #236; neither changes the native documentation step.
- 2026-12-16 — implement session: T004–T007 (Phase 3: US1 — Timed full validation)
- 2026-12-17 — T004–T007: local full and split modes matched at all 100 locations (210 documents). After syncing main e0cac8a3, tools: 700 passed, 4 skipped; split validation: 220 documents, 101 diagrams in order, all 408 timings observed. No benchmark dispatch or platform qualification.
- 2026-12-17 — Hosted evidence pending: run 49937557892 showed both named Ubuntu steps after application tests; Windows queued. Inspect both native logs on the next completed revision before relying on readiness timings.
- 2026-12-17 — paused after T007: Phase 3: US1 — Timed full validation (P1) done
- 2026-12-17 — resumed: T008 after phase 3 (PR #237 comment 7790726375). No benchmark dispatch authorized.
- 2026-12-17 — implement session: T008–T012 (Phase 4: US2 — Verified downloads and direct launch)
- 2026-12-17 — T008–T012: 201 distinct npm coordinates audited with no findings. Cold preparation retained 191 verified blobs; a fresh offline install with an unreachable registry rendered all 101 diagrams across 220 checked documents. Existing split and direct paths matched all 404 location/phase outcomes locally. Tools: 734 passed, 4 skipped; supply-chain tests: 8 passed; action pins and actionlint passed. Required jobs unchanged; benchmark disabled, no dispatch or platform qualification.
- 2026-12-17 — paused after T012: Phase 4: US2 — Verified downloads and direct launch (P1) done
- 2026-12-17 — resumed: T013 after phase 4 (PR #237 comment 7791277200). No benchmark dispatch.
- 2026-12-17 — implement session: T013–T015 (Phase 5: US3 — Located failures and cleanup)
- 2026-12-17 — T013–T015: tools 757 passed, 4 opt-in image tests skipped. Real Linux Chrome rendered the valid fixture, classified malformed syntax, and blocked a loopback image with no request received. A real hung launcher and child stopped at the test deadline. Full split and verified offline direct paths matched 220 documents, 101 diagrams and all 404 ordered location/phase outcomes. CodeQL: 0 alerts. Native fixtures run in both CI jobs; hosted results not yet confirmed. No benchmark dispatch or qualification.
- 2026-12-17 — paused after T015: Phase 5: US3 — Located failures and cleanup (P1) done
- 2026-12-17 — resumed: T016 after phase 5 (PR #237 comment 7792596548). Windows job 153963370638 failed T013: launcher delegate matched the child profile argument. Restrict marker to the child; preserve deadline and cleanup assertions (SC-004).
- 2026-12-17 — implement session: T016–T019 (Phase 6: US5 — Qualify each platform independently); no T018 dispatch authorization.
- 2026-12-17 — T016–T017: 61ae6f9 addresses the Windows fixture PID ambiguity (hosted rerun pending); 7fdd9b5 and 09f8a79 test and wire default-off paired evidence. Local focused checks: 85 passed, actionlint and action pins passed; CodeQL Python and Actions: 0 alerts. Required jobs and defaults unchanged.
- 2026-12-17 — paused after T017: T018 requires separate dispatch authorization. One implementation question open for @marvinbuss on PR #237. No benchmark dispatch, qualification or T019 removal.
- 2026-12-17 — resumed: T018. Implementation round 1 answered by @marvinbuss in PR #237 comment 7799754826: one pilot after required checks, not repeat dispatches or retries. Foundation CI 49959793794 passed both native jobs at d363683 and skipped the benchmark.
- 2026-12-17 — Synced main 4d5b5a9 (#253) in 8ba3a81: retained full split validation on Ubuntu and independent Windows, including the real fixture under the new job ID. Two parity failures reproduced before alignment; 50 focused tests, actionlint and action pins passed afterward.
- 2026-12-17 — paused at T018: no workflow dispatch capability in this session and no pilot run found. Implementation round 2 asks the maintainer for the single run URL after checks on the updated head. No benchmark results, platform qualification or T019 changes.
- 2026-12-17 — resumed: T018 pilot review only. Implementation round 2 answered by @marvinbuss in PR #237 comment 7802467215: Foundation CI 50018217715, attempt 1, dd3cc05. No additional runs, retries, T019 or adoption.
- 2026-12-17 — paused at T018 by maintainer request: verified all four archives, full location and SVG parity, measured transfers and costs in research.md. Each OS/cache group has 2/20 matched pairs, none invalid. Neither platform qualifies. Single pilot authorization exhausted; no retry, dispatch, T019 or default change.
- 2026-12-17 — Scope reopened from d4a2806c per maintainer direction relayed by the Project: prepare timing and diagnostics only; defer qualification and activation. Reopened clarify through converge and cleared prior approval for spec, plan and task changes. T018 remains incomplete on #222; no new spend, implementation or workflow changes authorized.
- 2026-12-17 — Clarify re-scan after the scope decision and two answered rounds: full checks, sequential isolation and the existing top-to-bottom visual retained; cache and shortcut branches deferred with their features. All coverage categories clear, 16/16 checklist items unchanged, no further questions. No implementation approval.
- 2026-12-17 — Plan updated: Standard track; one existing full path, default-off diagnostics. After renewed approval and #235 integration, remove draft benchmark and candidate surfaces with zero net workflow changes. Existing pilot and decisions preserved, no new qualification.
- 2026-12-17 — Replaced superseded work with four serial test-first tasks T025–T028. Prior task states pinned at d4a2806c; T018 remains unqualified and no former task is counted as completed in this scope.
- 2026-12-17 — Analysis pass 3 on b2d4fdd1: clean after rescope. 10/10 FR and SC, 4/4 constrained fields, 16/16 checklist items. T025 restores base-only shared assets and retains applicable tests; T026–T028 cover both stories and maintained documentation. No unmapped tasks, unresolved findings or accepted risks. Await renewed approval; #235 must land first.
- 2026-12-17 — Design validation only: full Markdown discovery, titles, references and fragments passed (230 documents, 102 fences); revised plan diagram passed offline render and SVG validation locally on Windows. One renewed approval question open. No new benchmark, workflow edit or implementation.
- 2026-12-17 — Approved by @marvinbuss on #237 comment 7805932128 for T025–T028 only at 7aacb47304b82f37ff35e65fce49ecdd01596eb1. #235 merged at 255fbb9ca2e00b1084ec8dda851a1bf254fd0fd2. Retain #253, full existing renderer and open #222. No benchmark, retry, qualification, adoption, activation or PR merge; material changes reopen approval.
- 2026-12-17 — Implement session: T025 (Phase 1: Setup and removal of draft-only paths). Integrated #235 at 255fbb9c; both sets of tests retained in merge 5b2f7e4. No scope change. Publication uses an isolated checkout with the verified guard because linked worktrees share hooks.
- 2026-12-17 — T025 on integrated #235: reproduced four default/workflow failures and four obsolete CLI paths before removal. Validator/static suites: 240 passed, 3 skipped locally; the opt-in real Mermaid syntax and offline image fixture passed separately. E2E live journey passed locally on the updated tree (previous disconnect: 50050467764/job/154295285965). Ruff and module checks passed; 240 documents checked, 104 fences discovered. Zero net workflow, renderer package or dependency audit change. No hosted benchmark or retry.
- 2026-12-17 — T025 hosted journey passed at f8f3340c (job 154333356498). Candidate guard correctly rejected mismatched inputs (154333355999): event base 255fbb9c vs actual first parent 04be7209 of f3990390. Synced current main in 35b0b97; unchanged Standard track. Full local publication scan, E2E and 240 focused tests passed after sync (two symlink skips, real renderer separately passed). No retry dispatched.
- 2026-12-17 — paused after T025: Phase 1: Setup and removal of draft-only paths done
- 2026-12-17 — resumed: T026 from c1d9f285 under #237 comment 7805932128. Session scope: Phase 2, US1 timing only.
- 2026-12-17 — T026: three failing tests reproduced lost zero boundaries and reports for unreached phases. Verified exact opt-in and default parity including duplicate fences and obsolete settings. Restored the original heading_fragments(path) for #235 after reproducing the hosted recovery-link failure (job 154337592238) locally. No guard or test relaxation. Combined static, real offline Mermaid and recovery-link checks: 249 passed, 2 symlink skips. Health fixture passed after warming backend imports; E2E and Ruff passed.
- 2026-12-17 — paused after T026: Phase 2: US1 timing done
- 2026-12-17 — resumed: T027 from daa94460 under #237 comment 7805932128. No competing continuation. Session scope: Phase 3, US2 diagnostics only.
- 2026-12-17 — T027: reproduced missing terminal failures and unsafe command text in hostile filenames. Static checks, validator with real offline browser and #235 recovery-link regression: 255 passed, 2 Windows symlink skips. CLI fixture exited 1 with and without diagnostics; only opted-in output included a single safe failure with the correct fence. Ruff passed; full Markdown/reference checks: 240 documents, 104 diagram locations. No workflow, dependency or renderer switch.
- 2026-12-17 — paused after T027: Phase 3: US2 diagnostics done
- 2026-12-17 — resumed: T028 from f1cb40f1 after verifying the approved ledger, completed checklist and no competing continuation. Phase 4: developer guide and full verification only.
- 2026-12-17 — T028 verification pending: guide 56acc22a on f1cb40f1. Local Windows checked all 240 documents and 105 locations. The full render failed on the first existing fence. A separate guide render produced a structurally valid SVG but exceeded the 300 s deadline; cleanup reported smoke_process_cleanup_failed and a locked temporary profile, masking the timeout as unclassified. Not a rendering pass. No deadlines or isolation changed. Verify the guide on ordinary native CI; retain this Windows gap for convergence.
- 2026-12-17 — Local ci.py check lacked prepared Terraform (now prepared) and reported publication_history_contains_private_origin on unrelated local history. Full ancestry of the candidate and main clean, complete independent checkout of all advertised heads and tags passed the guard; no affected refs modified or published. Prior Ubuntu job 154372931816 passed before the guide change. T028 remains open pending exact candidate verification.
- 2026-12-17 — T028 verified on e3883893: Ubuntu Foundation CI 50082716391 attempt 1 passed all required checks, including ci.py check and verify_docs.py. All 240 documents and 105 ordered SVG passes including guide index 30; one preparation and no timing by default. See research.md for the local Windows cleanup and timeout classification gap. No benchmark, hosted retry or Windows dispatch.
- 2026-12-17 — implementation complete for T025–T028; convergence must assess the Windows failure evidence.
- 2026-12-17 — Convergence pass 1 at 2433bd2e: reviewed both stories, 7 FR, 3 SC, four approved tasks, five removal/retention areas and the constitution. One HIGH partial gap F1 (FR-010/011, SC-009): verify_docs.py:335,349,526 cleanup can mask the primary timeout and leave an owned profile locked. Reproduced locally, see research.md. Added T029 only; no code changes.
- 2026-12-17 — Phase boundary after T028 and convergence pass 1. Implementation round 3 awaits explicit permission for T029 because #237 comment 7805932128 authorizes T025–T028 only. No benchmark, new renderer, deadline change or activation.
- 2026-12-17 — Implementation round 3 answered: @marvinbuss chose A in #237 comment 7811248760 at c307a491e21d3bcbaf5e0d69291392d76535db54. Authorizes T029 only and a convergence recheck. Keep renderer, deadlines, validation and ownership boundaries. No benchmark, dispatch, retry, qualification, activation or merge.
- 2026-12-17 — Implement session: T029 (Phase 5: Convergence). No competing continuation.
- 2026-12-17 — T029 from e3f61c1f: 5 red cases reproduced lost timeout and cancellation, missing process/profile cleanup signals and a transient profile lock. Windows now contains only the suspended owned launcher and its descendants in the existing job helper. The five-second hung-child fixture exited 1 with one located timeout, no remaining child PID or profile. Persistent cleanup failures preserved cancellation exit 130 or timeout exit 1 and both fixed cleanup codes; cleanup alone failed closed. Transient lock release did not rerender. Windows validation: 261 passed including real offline Mermaid, 2 unrelated symlink skips. Ruff, strict modules and all 240 documents / 105 fence locations passed.
- 2026-12-17 — implementation complete for T029 only; recheck convergence.
- 2026-12-17 — Converged after 2 passes; tests green at b6680f85231dda044cf5d902ef2feac480c7e7cf. F1 resolved. Both stories, all 7 requirements, 3 success criteria, 5 plan areas, T025–T029 and applicable constitution controls checked; no remaining gaps. Local Windows: T029 suite 261 passed, 2 unrelated symlink skips; 23 focused post-push tests and Ruff passed. No claim of a full Windows corpus run.
- 2026-12-17 — Ubuntu Foundation CI 50095288558, native job 154452456223: ci.py check passed (978 tools tests, 4 skips), one preparation, 240 documents, 105 ordered SVG passes including guide index 30, no diagnostic timings by default. E2E, candidate history and all four required checks passed. No workflow, audit or renderer dependency delta; no benchmark, qualification, activation or merge. Ready for independent reviews; #222 remains open.
- 2026-12-17 — review round 1: 1 applied, 0 rejected, 0 escalated
