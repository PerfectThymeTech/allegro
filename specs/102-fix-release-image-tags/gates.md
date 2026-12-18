---
feature: 102-fix-release-image-tags
issue: 102
awaiting: human
clarify: passed
clarify_rounds: 6
plan: done
tasks: done
analyze: in-progress
analyze_passes: 6
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 10
converge_gap_passes: 0
review_rounds: 14
updated: 2026-12-18
---

# Gate ledger: 102-fix-release-image-tags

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

- 2026-12-15 — spec created from issue #102; two [NEEDS CLARIFICATION] markers (unpublished-commit release policy, rescan before adding a version tag)
- 2026-12-15 — clarify round 1: 3 question(s) posted
- 2026-12-15 — clarify round 1 answers from @marvinbuss (PR #196 comment 7733573768) applied: Q1 A (missing commit image fails before any push; no build on the release path), Q2 A (rescan the published digest; FR-011), Q3 A (serialize publications by commit)
- 2026-12-15 — clarify round 1: 3 answered, 0 deferred
- 2026-12-15 — clarify round 2: 2 question(s) posted (all-or-nothing release across both images; serializing a release tag moved to another commit); spec gains a fail-closed edge case for a rescan that cannot complete
- 2026-12-15 — clarify round 2 answers from @marvinbuss (PR #196 comment 7737158882) applied: Q1 A (pair preflight before either version tag; FR-012, partial publication and recovery; FR-013), Q2 A (serialize release runs for the same version tag across commits; FR-004)
- 2026-12-15 — clarify round 2: 2 answered, 0 deferred
- 2026-12-15 — clarify passed after 2 round(s); fresh scan found no remaining questions
- 2026-12-15 — stopped before plan at the maintainer's request (PR #196 comment 7737158882): planning, implementation and publication wait for a maintainer instruction
- 2026-12-15 — resumed planning at the maintainer’s request (PR #196 comment 7737801170)
- 2026-12-15 — plan created or updated
- 2026-12-15 — tasks created or updated
- 2026-12-15 — analyze pass 1: 3 finding(s) posted as questions (I1 commit tag absence, I2 scan severity, I3 job permissions and guard assertions)
- 2026-12-15 — analysis pass 1: @marvinbuss answered Q1 A, Q2 A, Q3 A (PR #196 comment 7742596503); refresh the unapproved design and tasks for strict absence, shared scan policy and per-role guards. No implementation approval.
- 2026-12-15 — plan created or updated: shared tag absence and redacted scan checks, separate package setup and exact role permissions (I1–I3)
- 2026-12-15 — tasks created or updated: aligned T003–T004, T006–T007, T009–T010 and T012 with I1–I3; all 17 task IDs retained
- 2026-12-15 — analyze pass 2: I1–I3 resolved by @marvinbuss’s answers; 13/13 requirements and 4/4 success criteria covered, 19/19 model fields mapped, no unresolved findings, no accepted risks, 0 unchecked checklist items
- 2026-12-15 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-15 — approved for implementation by @marvinbuss (PR #196 comment 7743572590)
- 2026-12-15 — implement session: T001 (Phase 1: Setup — reproduce both bugs)
- 2026-12-15 — T001: 13 existing checks passed; three new cases failed as expected on the extra SHA tag for runtime and management and distinct main/release groups for one commit. Keep these tests enabled through T012.
- 2026-12-15 — paused after T001: Phase 1: Setup — reproduce both bugs done
- 2026-12-15 — resumed: T002 (PR #196 comment 7744517164)
- 2026-12-15 — implement session: T002–T003 (Phase 2: Foundation — test boundaries)
- 2026-12-15 — T002–T003: offline digest summaries passed for both images. After syncing main, tools: 653 passed, 4 skipped, 25 expected failures (20 strict lookups for T006, 2 role checks and 3 T001 regressions for T012). Ruff, action pins and draft gates passed.
- 2026-12-15 — paused after T003: Phase 2: Foundation — test boundaries done
- 2026-12-15 — resumed: T004 (PR #196 comment 7745393748)
- 2026-12-15 — implement session: T004–T009 (Phase 3: User Story 1 — release the existing pair)
- 2026-12-15 — T004–T009: 117 offline release checks passed. Tools: 788 passed, 4 skipped, 5 expected failures in workflow tag selection, grouping and job roles for T012. Pre-commit, action pins, document links and draft gates passed. No live publication.
- 2026-12-15 — paused after T009: Phase 3: User Story 1 — release the existing pair done
- 2026-12-15 — resumed: T010 (PR #196 comment 7746567441)
- 2026-12-15 — implement session: T010–T013 (Phase 4: User Story 3 — serialize conflicting publications)
- 2026-12-15 — T010–T013: verified both concurrency keys, ref routing, scan gate and moved-version replay offline. All 249 focused checks passed. Full ci.py check passed (809 passed, 4 skipped), action pins and draft gates passed, 190 documents validated and 91 diagrams rendered. No images published or live scheduler tests.
- 2026-12-15 — paused after T013: Phase 4: User Story 3 — serialize conflicting publications done
- 2026-12-15 — resumed: T014 (PR #196 comment 7747337134)
- 2026-12-15 — implement session: T014–T016 (Phase 5: User Story 2 — unpublished commit)
- 2026-12-15 — T014–T016: confirmed missing-source failures and recovery offline for runtime, management and both; denial and timeout remain distinct. Linux ci.py check passed (818 passed, 4 skipped); 190 documents and 91 diagrams verified. Classifier tests now select Git Bash on Windows after CI run 49625316668 selected WSL. No images published.
- 2026-12-15 — paused after T016: Phase 5: User Story 2 — unpublished commit done
- 2026-12-15 — resumed: T017 (PR #196 comment 7747926191)
- 2026-12-15 — implement session: T017 (Phase 6: Cross-cutting validation)
- 2026-12-15 — T017: 188 offline publication tests passed, including paired promotion, blocked writes and moved versions. Checked the runbook against missing sources, displaced waiters, partial and uncertain writes. Action pins passed (23 files); Linux ci.py check passed (818 passed, 4 skipped); 190 documents verified and 91 diagrams rendered. Windows source and tooling checks passed in job 152852178017. Concurrency verified by workflow contracts, not live scheduling. No images published.
- 2026-12-15 — implementation complete
- 2026-12-15 — Pass 1: checked 13 requirements, 4 success criteria, 12 acceptance scenarios, 7 plan targets and 17 tasks against the implementation and constitution. No gaps. Action pins and Linux ci.py check passed again (818 passed, 4 skipped). Hosted CI and independent reviews remain required before merge.
- 2026-12-15 — converged after 1 pass(es); tests green
- 2026-12-15 — review round 1: 1 applied, 0 rejected, 2 escalated
- 2026-12-15 — T018 (review 4937123568): require a single digest-bound image manifest for both release sources and repair. Offline OCI index and Docker list regressions reached copy before the fix; 205 publication checks now pass.
- 2026-12-15 — T019 (review 4937124027): read-only routing now rejects a 129-character release before either output. Push and manual dispatch accept 128; coordinator independently rejects 129 before lookup. 208 offline publication tests and action pins passed.
- 2026-12-15 — Pass 2: no gaps across 13 requirements, 4 success criteria, 12 scenarios, 7 plan targets and 19 tasks. 208 offline publication tests, changed-file hooks and action pins passed. On afa7aa2, source and tooling passed on Windows and Linux and Linux rendered the documentation (Foundation CI 49664786701). No live writes.
- 2026-12-15 — converged after 2 pass(es); tests green
- 2026-12-15 — review round 2: 2 applied (maintainer fixes already at head), 0 rejected, 0 escalated; confirmed T018 (3533008e8f) and T019 (afa7aa2a0f)
- 2026-12-16 — review round 3: 0 applied, 0 rejected, 2 escalated; focused offline pytest command denied before execution, so the duplicate JSON field fixes remain unverified
- 2026-12-16 — T020 (review 4938981551): eight synthetic duplicate-field cases previously reported clean. Local and pair scans now fail with a fixed redacted message, no version writes. All 154 offline release tests passed.
- 2026-12-16 — T021 (review 4938981560): 24 offline registry regressions failed before the fix. Duplicate keys in registry JSON now block commit checks and pair preflight with fixed errors, never proving absence. Both publication suites passed (240 tests).
- 2026-12-16 — Pass 3: converged after the duplicate-key fixes (21/21 tasks). All 240 locked offline publication tests, Ruff and action pins passed. Foundation CI 49691348020 passed on 87fcd21. Review decisions for 4938981551 and 4938981560 remain outside this pass.
- 2026-12-16 — review round 4: 2 applied (maintainer fixes already at head), 0 rejected, 0 escalated; confirmed T020 (36493e44c) and T021 (87fcd212b) in the two already-resolved spec-conformance threads
- 2026-12-16 — review round 5: 0 applied, 0 rejected, 1 escalated; triage round limit reached for Alpine package inventory coverage (FR-005, FR-011)
- 2026-12-16 — review round 6: 0 applied, 0 rejected, 2 escalated; triage round limit reached for anonymous image pull verification (FR-006, FR-013) and strict registry and scan JSON decoding (FR-005, FR-008, FR-011, FR-012)
- 2026-12-16 — T022 (4942592088): all six incomplete Alpine inventory regressions initially returned clean. Both publication paths now require a populated package list. 98 focused offline tests passed.
- 2026-12-16 — T023 (4942664381): 25 new regressions exposed nonstandard numbers in otherwise valid evidence. One strict decoder now rejects them and duplicate keys at every depth; 162 focused offline tests passed.
- 2026-12-16 — T024 (4942664373): 21 regressions initially failed on manifest-only checks. Anonymous reads now verify config and all layer bytes within limits. Missing config, first or last layer on either release image reports partial publication and stops writes. All 325 offline publication and int-copy tests, Ruff and publication script types passed.
- 2026-12-16 — Pass 4: converged after T022–T024. No gaps across 13 requirements, 4 success criteria, 12 scenarios, 7 plan targets and 24 tasks. All 325 offline publication and int-copy tests passed; Ruff, mypy on the three publication scripts, action pins and documentation links passed. The Windows source and tooling check passed on 14a5e58 (job 153338983456). Local broad checks encountered missing backend packages, a management subprocess timeout and an all-refs origin check matching unrelated history only. No live registry operations.
- 2026-12-16 — review round 7: 3 applied (maintainer fixes already at head), 0 rejected, 0 escalated; confirmed T022 (380ff045), T023 (8a6d2f25) and T024 (14a5e582) in the three already-resolved threads
- 2026-12-16 — T025 (review 6369732796, finding 1): 13 regressions demonstrated lost observed digest evidence on blob failure. Both paths now retain the validated manifest digest without claiming verification, including a version differing from preflight. All 327 offline publication and int-copy cases passed.
- 2026-12-16 — T026 (review 6369732796, finding 2): five offline cases exposed unbounded authorization or late verification. One deadline now covers authorization, content and both release rechecks. Expiry preserves partial status and stops further writes. The Linux blocking-read guard interrupted a 3 s stall after 0.151 s on a 0.15 s budget and restored the alarm. All 333 publication and int-copy tests and action pins passed.
- 2026-12-16 — Pass 5: converged after T025 and T026. No gaps across 13 requirements, 4 success criteria, 12 scenarios, 7 plan targets and 26 tasks. All 333 offline publication and int-copy tests passed, including 26 focused review and workflow cases. Ruff, Windows and Linux type checks, action pins and document links passed. The publication guard passed on a full-depth clone of this branch (other local refs matched in the shared clone). Hosted Windows and Linux source and tooling checks passed on 0c1b714 (run 49788656169). Fresh independent review is still required.
- 2026-12-16 — review round 8: 0 applied, 0 rejected, 3 escalated; triage round limit reached for scanner cache persistence, strict post-copy digest rechecks, and bounded failed-copy reconciliation
- 2026-12-16 — T027 (4945431455): confirmed Trivy v0.76.2 maps --cache-backend memory to NewMemoryCache. The invocation assertion failed in 68 cases before the fix; 109 focused offline tests passed with the memory cache, private reports and Docker logging disabled.
- 2026-12-16 — T028 (4945435270): 12 previously successful releases with invalid post-pull bytes or media types now fail partial for either tag and either image. Rechecks share the original deadline, keep validated evidence and stop further writes. All 345 offline publication and int-copy cases passed.
- 2026-12-16 — T029 (4945435283): 10 readback cases exposed eager or unvalidated responses. A 30 s limit including authorization and 4 MiB response cap now protect the summary. Both images retain unknown write state on expiry, oversize or malformed evidence, with no later write; conflicting validated digests stay visible. All 359 offline publication and int-copy tests passed.
- 2026-12-16 — review round 9: 3 applied (maintainer fixes already at head), 0 rejected, 0 escalated; confirmed T027 (e0541b9ce7), T028 (2d3f0bcd68) and T029 (5ce5010eba) in the three already-resolved threads
- 2026-12-16 — Pass 6: converged after T027–T029. No gaps across 13 requirements, 4 success criteria, 12 scenarios, 7 plan targets and 29 tasks. All 359 offline publication and int-copy tests passed, including 104 focused cases. Windows/Linux script type checks, action pins, documentation links and applicable hooks in a full-depth branch clone passed. Hosted Windows and Linux source and tooling checks passed on 5ce5010 (run 49794735443). Integrated the ledger-only round 9 acknowledgements before recording this pass.
- 2026-12-16 — T030 (review 6371729835, finding 1): both moved-tag summary tests and the workflow guard failed before the fix. The commit job now reports the verified pull digest directly, without a second lookup. Failed pulls still report validated evidence as unverified. 361 offline publication and int-copy tests and action pins passed.
- 2026-12-16 — T031 (review 6371729835, finding 2): all eight listing/manifest timeout and size regressions read past the limit before the fix. Authorization, listing and destination now share one 30 s deadline and one access context with bounded streams. Expiry or oversize blocks the commit job before build with a fixed error. All 369 offline publication and int-copy tests passed.
- 2026-12-16 — Pass 7: converged after T030 and T031. No gaps across 13 requirements, 4 success criteria, 12 scenarios, 7 plan targets and 31 tasks. All 369 locked offline publication and int-copy tests passed. Windows/Linux verifier type checks, workflow pins, documentation links and applicable hooks on a full-depth branch clone passed. Hosted Windows and Linux source and tooling checks passed on 0ce0c58 (run 49807694563). Independent review is still required.
- 2026-12-16 — review round 10: 0 applied, 0 rejected, 1 escalated; triage round limit reached for release-wide deadline and partial-publication reporting (FR-013, review 4946821062)
- 2026-12-16 — T032 (4946821062): all 16 new deadline and workflow regressions failed before the fix. The release clock starts before checkout and reserves two of the existing 45 minutes for reporting and overhead. Fake-clock tests preserve written, verified, unknown and unattempted states on expiry with no later writes. All 385 offline publication and int-copy tests passed. Executed the first step offline on Ubuntu and confirmed the monotonic timestamp across processes.
- 2026-12-16 — Pass 8: converged after T032. No gaps across 13 requirements, 4 success criteria, 12 scenarios, 7 plan targets and 32 tasks. All 385 offline publication and int-copy tests passed on b0b86a1, as did Windows/Linux script type checks, action pins, documentation links and applicable hooks in a full-depth branch clone. No registry or live release tests. Review disposition and hosted checks are separate.
- 2026-12-16 — review round 11: 1 applied (maintainer fix already at head), 0 rejected, 0 escalated; confirmed T032 (b0b86a1d7) in the already-resolved spec-conformance thread 4946821062 against the workflow, coordinator, and offline regression assertions
- 2026-12-16 — T033 (review 6377563682, finding 1, applied): 16 combined source/destination cases failed before the fix. Both packages now report a confirmed duplicate independently of source failure; without source evidence a 404 remains inconclusive. The same deadline shrank from 9 to 5 seconds in the fake registry, with no scans or writes. All 401 offline publication and int-copy checks passed.
- 2026-12-16 — T034 (review 6377563682, finding 2, applied): expanded 12 management-only cases to 24 named cases across both images. Mismatch fixtures pair the affected image bytes with a media type or digest from the other package. All 40 focused cases (24 ambiguous sources and 16 combined diagnostics) passed with no scans or writes.
- 2026-12-16 — Pass 9: converged after T033 and T034, addressing both findings in review 6377563682. No gaps across 13 requirements, 4 success criteria, 12 scenarios, 7 plan targets and 34 tasks. All 413 locked offline publication and int-copy cases passed, including 40 focused regressions. Script type checks for Windows and Linux, action pins, documentation links and applicable hooks on a full-depth branch clone passed. Hosted CI and independent conformance review remain separate gates.
- 2026-12-17 — T035 (4954121791, applied): the old launcher allowed a synthetic late write. The owned Docker group now stops and is waited for within the copy budget before readback. Failed shutdown skips readback; a timeout plus 404 stays unknown. The real local launcher regression passed on Windows and an offline Ubuntu process-group check prevented a delayed write. Both images passed timeout and no-retry cases.
- 2026-12-17 — T036 (4954290872, applied): the original check accepted contradictory 404s. The verifier now requires a single JSON error envelope without image media types, digest headers or manifest fields. Fourteen contradictory response cases across both packages fail commit and release preflight without writes and leave failed-copy readback unknown. The 115 focused registry checks passed.
- 2026-12-17 — T037 (4954290881, applied): selected a single linux/amd64 Docker export and platform push. Per maintainer decision, retain minimal Buildx evidence as a separate Actions artifact per image with default retention. Check commit, run, attempt, local image and verified public digest/configuration, reject mismatches and retain index verification only for historical int copies. 27 focused offline cases passed using synthetic Docker and registry evidence; no live image build or push.
- 2026-12-17 — Pass 10: converged after T035–T037 for the three release review findings. No gaps across 13 requirements, 4 success criteria, 12 scenarios and 37 tasks. All 454 offline tests passed, including the launcher, both package paths, provenance and historical int-copy coverage. Windows/Linux script types, action pins, documentation links and applicable hooks on a full-depth clone passed. Export and registry evidence were synthetic; Docker daemon unavailable. No publication. Independent re-review and hosted CI remain separate gates.
- 2026-12-17 — review round 12: 1 applied, 0 rejected, 4 escalated; enforced string-only optional MANIFEST_UNKNOWN detail for both images (4954916175). All 36 focused offline cases passed, including 10 that failed before the fix. The broader suite passed 445 cases; 23 workflow assertions read the base workflow restored by triage. No publication.
- 2026-12-17 — Reopened design after round 12: @marvinbuss confirmed direction only in PR #196 discussions 4955821846, 4955821860, 4955821848 and 4955821865. Enhanced track (irreversible writes, durable state and access boundary; constitution 4.0.0). Earlier approval does not cover this scope. Affected retries and releases on hold. No implementation, infrastructure, shared workflow or permission changes authorized.
- 2026-12-17 — Clarify round 3: four design-only answers by @marvinbuss (linked under Session 2026-12-17 in spec.md), zero deferrals. Fresh requirements scan: no unresolved product intent or markers; checklist remains 16/16. Owner review, storage access model, CI coordination and fresh implementation approval are outstanding design gates, not granted by these answers.
- 2026-12-17 — Enhanced plan updated: one design for signal cleanup, bounded config/encoding/DiffID proof, existing Linux smoke integration and durable per-destination claims. Azure platform, security/identity, CI and release/registry owner reviews pending. Storage identity proposal conflicts with current FR-010 until separately decided. No live evidence, new permissions, workflow wiring or implementation approved.
- 2026-12-17 — Tasks updated: preserve T001–T037 and add T038–T048 unchecked for the four decisions, external prerequisites and proof. No new implementation is authorized. Shared workflow and platform wiring are dedicated dependencies.
- 2026-12-17 — Review round 13 reconciled from PR #196 comment 7792927333 (run 49958847337 could not commit the ledger): 0 applied, 0 rejected, 8 escalated. The four design-only directions stand. Additional feedback concerns a protected hold, shared workflow ownership, unguarded rerun/repair guidance and reservation order. No thread disposition or implementation approval inferred.
- 2026-12-17 — Analyze pass 3 on dbb4161e plus the FR-017/T045 ordering clarification: 24/24 requirements and success criteria mapped, 26/26 model fields covered, 17 scenarios and 48 tasks (11 pending). Two decisions posted: I4 HIGH journal ownership and FR-010 access, C1 CRITICAL protected hold, legacy/rerun and manual recovery exclusion, dedicated CI ownership of existing workflow diff. No accepted risks. Four design directions remain settled; all eight review threads remain open. Awaiting human decisions, independent domain reviews and renewed approval; no implementation or activation.
- 2026-12-17 — analysis pass 3 answers integrated; spec revision reopened clarify and all downstream gates
- 2026-12-17 — clarify round 4: 0 questions; revised requirements have no remaining ambiguities
- 2026-12-17 — plan updated for Q1/Q2 ownership, protected hold and review evidence
- 2026-12-17 — tasks updated to cover protected hold, scoped publisher roles and read-only interim recovery
- 2026-12-17 — SC-004 updated to specify OIDC and journal roles; rechecking clarification and downstream gates
- 2026-12-17 — clarify round 5: 0 questions; role and hold acceptance criteria are clear
- 2026-12-17 — plan revalidated against final FR-010 and SC-004 permission criteria
- 2026-12-17 — tasks revalidated against final access model, hold prerequisites and recovery guard
- 2026-12-17 — task T038 now explicitly sequences hold proof before workflow transfer per Q2
- 2026-12-17 — tasks revalidated after explicit CI-owner transfer sequence
- 2026-12-17 — completed T003/T012 clarified as historical; CI-owned hold and permission work remains pending
- 2026-12-17 — tasks revalidated with historical workflow work excluded from final feature scope
- 2026-12-17 — analyze passed after 4 passes; pending independent reviews and renewed implementation approval
- 2026-12-17 — review round 14: 1 applied (existing reservation-order documentation verified; thread already resolved), 0 rejected, 3 escalated. Maintainer confirmed Q2:A: keep publication and write recovery on hold; T038 needs independent proof of the protected hold before CI-owner transfer, and T045/T046 need guarded enforcement and matching runbook guidance. No implementation approval or operational authorization.
- 2026-12-17 — Reopened all dependent gates for the requested inactive increment assessment under adopted Constitution 5.0.0 (main 04be7209139035cbe09bc5db921cf7137f403905, PR #270). Preserve the prior design decisions, evidence and hold. No implementation, deferral, workflow transfer, publication or merge approved.
- 2026-12-17 — Clarify round 6: applied the explicit request to separate inactive work where feasible and the existing maintainer Q1:A/Q2:A decisions (PR comment 7799683748). No new intent questions or deferrals; 16/16 requirements checklist items remain checked. An offline-only child is a proposal for human decision, not authority to start T038. Prior approval question superseded, not answered.
- 2026-12-17 — Plan updated: on main 04be7209 the publisher has no path exclusion, and the integration preview retains images.yml plus reachable scripts and manual repair. No X deferral requested or approved. Proposed Standard child: release tooling owns O1–O3, test-only comparison and rollback proof; separate child approval before code. CI and release own proof before any main push; release engineering owns future activation under #102. Four parent reviews still pending.
- 2026-12-17 — Tasks updated: O1–O3 are a two-step handoff to a separate child, not selectable on #196. Keep 37 historical tasks, 11 gated parent tasks; bind tests to behavior changes, serialize shared release tests, require transfer proof with workflow assertions and read-only recovery. Approval stays pending.
- 2026-12-17 — Analyze pass 5 on design 78262508bbd077fccac39e0f4c23193c4d8f2f15: 1 critical finding posted as a question (X1). Active callers and shared workflow exclude #196 from disabled treatment. Request only a child boundary decision. All 26 parent FR/SC and 26 constrained fields mapped; O1–O3 separate. Seven unresolved reviews; no risk acceptance, review deferral, hold evidence or implementation approval.
- 2026-12-17 — Pass 5 Q1 answered B by @marvinbuss at f3a58fcb0b8d5bba04de82c2a8a3671ae6d6e6f0 ([decision](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7810330740)): park the standalone replay proposed at 78262508. No child or implementation. X1 remains blocking, not accepted risk; analysis awaits human evidence. Keep #102, T038–T048 and publication on hold, seven findings open and recovery read-only. Release/registry, CI, security/identity and Azure platform reviews, protected-hold proof and fresh approval remain required. No deferral, workflow transfer, retry, repair, live operation or merge authorized.
- 2026-12-18 — Analyze pass 6 at 65024149aadea22c5b4a31684ffcc7a67e9e2336 after the maintainer merged 931e6302: [v6 reconciliation](research.md#parent-reassessment-under-constitution-600). XV permits qualifying distribution, not promotion or overrides of unverified controls and explicit holds. No change to parent commitments, design or tasks. Pass 5 B remains parked. X1 remains critical; one evidence question for CI/release. Four independent reviews, protected-hold proof and fresh approval pending; no accepted risk, no implementation or operational authorization.
- 2026-12-18 — Evidence at 65024149: [candidate history passed](https://github.com/PerfectThymeTech/allegro/actions/runs/50195914703/job/154804780274); [SDD blocked](https://github.com/PerfectThymeTech/allegro/actions/runs/50195914836/job/154804780216) with seven escalated threads and T038–T048 pending. All 26 FR/SC and 26 model fields mapped. Existing four focused quickstart suites passed offline on Windows (477 tests). Synthetic results do not qualify the Linux export, content proof, signal cleanup, durable claims, protected transfer or repair.
- 2026-12-18 — Pass 6 Q1 answered for b45ffa73be6ad5d6a859e93b015f9ec4aae9f543: [@marvinbuss will coordinate both CI and release evidence](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7826881672). Ownership only: independent proof pending for both writers and both packages, old refs, historical reruns, missing or invalid activation settings and direct manual copies. No hold proven or lifted. X1 remains blocking, not accepted risk. All four independent reviews and seven findings remain open. Keep T038–T048 and publication on hold, recovery read-only and the replay parked. No implementation, transfer, retry, repair, live operation or merge authorized.
