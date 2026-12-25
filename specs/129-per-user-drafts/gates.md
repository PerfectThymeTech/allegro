---
feature: 129-per-user-drafts
issue: 129
awaiting: agent
clarify: passed
clarify_rounds: 4
plan: done
tasks: done
analyze: passed
analyze_passes: 8
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 2
converge_gap_passes: 1
review_rounds: 16
updated: 2026-12-25
---

# Gate ledger: 129-per-user-drafts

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

## Enhanced review decision — synthetic host only

**Constitution X–XI:** [@marvinbuss approved](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897677535)
the spec, plan and T001–T013 at [8b45fce](https://github.com/PerfectThymeTech/allegro/commit/8b45fce38c02372833e96771268df18ca42f5e78)
only for the reversible pre-production increment in the disposable synthetic
host. No shipped opt-in, live binding, real data, privilege or retention change,
provisioning or migration. Destroy the fixture and revert the revision to undo.
Stop on live effects or uncertain isolation or rollback; require evidence,
independent review and renewed approval. No deployment, activation or merge authorized.

**Before merge (not deferred):** the Console drafts owner must attach
revision-specific [shared-writer race results](quickstart.md#maintenance-races)
(T005/T009, including default prompt maintenance against first save and update)
and [disabled parity comparisons](quickstart.md#disabled-parity-matrix) (T013)
to this ledger or PR #290. Cover defaults, absent/invalid settings and every
environment through upgrade and rollback, zero extra operations or live effects,
and teardown. This proof is pending. CI, independent PR reviews and publication
checks remain mandatory.

**Explicitly deferred independent design reviews:** identity/security (revocation and
isolation), data/privacy (deletion, retention, backups and audit recovery) and
management/platform (all writers, mixed versions, rollback, capacity and cost).
The Console drafts owner keeps [#298](https://github.com/PerfectThymeTech/allegro/issues/298)
open after merge and links each independent reviewer, exact resulting revision,
decision, [required evidence](plan.md#isolation-and-review-checkpoints) without
sensitive content and resolution of blockers **before first activation or any
affected live operation, whichever comes first**, including planning,
provisioning, deployment or qualification. Reassess changes. The environment
owner must authorize live actions separately; #298 is not authorization.

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-20 — clarify round 1: 5 questions posted
- 2026-12-20 — Specification rewrite requested in [PR #290](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896798017) against #129 as revised 2026-12-20 23:34 UTC. Reset clarify and all later gates; superseded the five unanswered questions from 951fa9e. Preserved owner scope, mandatory updates and advisory overlaps. No decisions inferred or implementation approved.
- 2026-12-20 — clarify round 1: 3 questions posted after rewrite fa040b6 (overlap disclosure, retention and role loss, single shell-to-review flow). Awaiting fresh answers; no prior answers applied.
- 2026-12-20 — clarify round 1: 3 answered, 0 deferred by @marvinbuss in [the rewritten batch](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896975436) (A/A/A). Clarification only, not intent approval.
- 2026-12-20 — clarify passed after 1 round; fresh scan found no remaining questions. Checklist 16/16. Enforcing current role and binding the approved retention rule require design evidence; no new permission, duration or approval inferred.
- 2026-12-20 — plan created or updated: Enhanced (v7 X), disabled across environments. Independent domain review evidence required before intent; no deferral or live authority assumed.
- 2026-12-21 — tasks created or updated: 13 unchecked tasks, tests paired with behavior. No implementation approval.
- 2026-12-21 — analyze pass 1: 2 findings posted as questions against d18e263. A1 HIGH: independent identity/security, data/privacy and management/platform design decisions outstanding (X); no deferral. A2 HIGH: coordinate maintenance publication in T005/T009. All 9 FRs and 5 SCs mapped, 0 accepted risks. Awaiting human input, not approval.
- 2026-12-21 — Analysis pass 1 answered by @marvinbuss [Q1 B, Q2 A](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897217742). Narrowed plan to synthetic-only and made version coordination repository-wide. Reopened tasks, analysis and approval; no implementation, live action, access, retention duration or deferral approved.
- 2026-12-21 — Tasks revised after pass 1: T005/T009 include default prompt maintenance, marker initialization, conflict reload and disabled parity. T006 isolates composition, T013 compares every environment through rollback. Retained 13 unchecked tasks.
- 2026-12-21 — Analyze pass 2 on 2a39d6b: 1 finding posted as a question. A2 resolved in the design and T005/T009. A1 HIGH remains: link draft activation for a later explicit X decision or supply independent decisions before intent. 14/14 requirements and criteria mapped, 13 tasks, no accepted risks or approvals. Existing maintenance and persistence baseline: 43 tests passed, not proof of future inactivity or races.
- 2026-12-21 — Analysis pass 2 Q1 A at 09e76ff5: [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897505028) supplied [#298](https://github.com/PerfectThymeTech/allegro/issues/298), verified open under #129. Plan updated with accountable owners and evidence; reopened tasks, analysis and approval. Only the isolated reversible host is a candidate under X. No deferral, implementation or live action approved.
- 2026-12-21 — Revalidated all 13 unchecked tasks after the handoff update. T005/T009 cover every writer and T013 covers disabled parity through rollback. No task or scope change. Existing maintenance and persistence suites: 43 passed; not implementation or live evidence.
- 2026-12-21 — Analyze passed after 3 passes on [8b45fce](https://github.com/PerfectThymeTech/allegro/commit/8b45fce38c02372833e96771268df18ca42f5e78). A1 resolved by the verified #298 handoff and conditional X proposal; A2 remains covered by T005/T009. 14/14 mapped, 16/16 checklist items, no unresolved findings or accepted risks. Awaiting one explicit intent and review-timing decision. No deferrals granted; all 13 tasks and merge evidence pending.
- 2026-12-21 — approved for implementation by @marvinbuss in [PR #290](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897677535): synthetic-only spec, plan and T001–T013 at 8b45fce38c02372833e96771268df18ca42f5e78, checklist 16/16. Explicit X deferral of identity/security, data/privacy and management/platform design reviews to #298 under the decision above. No other deferrals or live authorization.
- 2026-12-21 — implement session: T001 (Phase 1: Setup)
- 2026-12-21 — T001: 98 targeted management tests passed in the disposable workspace (composition, entry point, persistence, default prompts). Two synthetic owners and stores; isolated revocation, clock and reopen checks. Ordinary composition: nine application pages, 12 API paths, both draft reads absent, no new async Cosmos client, two three-operation batches for bootstrap and publish, no write on stale retry. T005/T009 and T013 evidence remains mandatory.
- 2026-12-21 — paused after T001: Phase 1: Setup done. 961ec832 passed project check (1246 passed, 5 skipped), targeted management tests and draft SDD checks. Next T002–T003; no shipped code changes.
- 2026-12-21 — resumed: T002 (automatic continuation 1)
- 2026-12-21 — implement session: T002–T003 (Phase 2: Foundations)
- 2026-12-21 — T002: 166 tests passed in the disposable management workspace (draft contracts, identity, configuration draft and ordinary composition); project check passed (1246 passed, 5 skipped). Scope, expiry, current entitlement, session revocation, CSRF and socket handshake/event checks are isolated from shipped composition.
- 2026-12-21 — T003: 254 targeted management tests passed in the disposable workspace (two warnings: blocked outbound socket and unawaited Reflex mock in existing tests); project check passed (1246 passed, 5 skipped). Seven receipt cases covered all four actions, cross-midnight retry, divergence, missing duplicate, fixed fields and original expiry. Only the synthetic double constructs the draft audit adapter; no live binding or retention change.
- 2026-12-21 — paused after T003: Phase 2: Foundations done. T002 (4c33a28f) and T003 (29db12d4) pushed separately. Next T004–T007. No draft routes, shipped opt-in or live activation.
- 2026-12-21 — resumed: T004 (automatic continuation 2)
- 2026-12-21 — implement session: T004–T007 (Phase 3: US1 — Resume and undo work)
- 2026-12-21 — T004: comparison and draft contracts passed (7 tests), Ruff and strict mypy clean. Five kinds, stable identity, add/edit/remove, retained timestamps, reversion and accessible labels covered.
- 2026-12-21 — T005: 87 targeted storage, publication, capability and maintenance cases passed; Ruff and strict mypy passed. Separate writers on both disposable partitions raced first save vs default maintenance in both orders; loser rejected without partial state or success audit. Verified seed, initialization failure, marker loss, owner versions, conditional deletion, expiry, rollback and no non-revision probes. T009 update/publish races and T013 disabled parity remain required.
- 2026-12-21 — T006: Guarded owner load/save and confirmed target/all discard exercised across two editors, sessions and actors. Rejected forged scope, duplicate keys, stale writes, secret content and in-flight revocation. Eight targeted modules passed in the disposable management workspace with the Reflex skeleton (direct checkout startup lacked that skeleton); strict management mypy and Ruff passed. Only the synthetic fixture mounts the router.
- 2026-12-21 — T007: Five owned Chrome journeys passed (two synthetic, three disabled): save both sections, sign out and verify session invalidation, restore on a fresh device, cancel and confirm single discard, stale tab reload, whole discard, session notices and original publish flows. Management non-browser suite passed in disposable workspace; project check passed (1246 passed, 5 skipped). Only the owned local host requests the synthetic binding. No activation or live data.
- 2026-12-21 — paused after T007: Phase 3: US1 — Resume and undo work done. T004 (ee8db60a), T005 (f440bf25), T006 (936a4c0f) and T007 (b916caa5) pushed separately. Next T008–T010. Synthetic-only; #298 reviews, T009 races, T013 parity and independent PR checks still required.
- 2026-12-21 — resumed: T008–T010, Phase 4 (synthetic review, reconciliation and publication only)
- 2026-12-21 — T008: 24 tests passed across draft unit, contract and integration modules; Ruff and strict management mypy passed. Verified field reconciliation, deletion and identical edits, scoped unexpired overlap with advisory failure, and no writes for stale, incomplete or dangling-reference updates.
- 2026-12-21 — T009: 136 tests passed across seven draft, publication, maintenance, capability and audit modules; Ruff and strict management mypy passed. Both synthetic stores exercised separate maintenance writers against save/update/reviewed publish in both orders. Verified no partial writes at all seven batch positions, stale review rejection, authority retry, revocation, limits, sensitive confirmation, warnings vs blockers and two editors publishing consecutive revisions with audit outage. No live entry point change.
- 2026-12-21 — T010: Eight Chrome journeys passed, covering both themes, wide and 320px controls, keyboard focus return, cancellation, stale update before fresh review, published number, confirmation and an unsaved tab, conditional fixture badge, disabled v2 and both original editor journeys. Disposable management non-browser suite passed; project check passed (1246 passed, 5 skipped). Follow-up targeted review tests, Ruff and strict mypy passed after bounding advisory lookup and verifying publication still succeeds at the scan limit.
- 2026-12-21 — paused after T010: task range T008–T010 done. Phase 4 pushed separately (cd6a423b, 61f36adf, f4dbfa9d); CodeQL reported no Python alerts. Next T011: synthetic audit recovery and privacy. No activation.
- 2026-12-21 — resumed: T011 (automatic continuation 4)
- 2026-12-21 — implement session: T011 (Phase 5: US3 — Attribute saved actions safely)
- 2026-12-21 — T011: Reproduced lost commit responses and missing recovery before the fix. Verified owner-only replay on load (at most eight receipts and one second), two-second delivery bound, exact duplicate and expiry checks, conditioned acknowledgement, fixed alerts, content exclusion and no repeat publication or newer-draft mutation after restart. 37 focused tests, management non-browser suite and three Chrome review journeys passed. Project check: 1246 passed, 5 skipped. Synthetic only; no live binding or policy changes.
- 2026-12-21 — paused after T011: Phase 5: US3 — Attribute saved actions safely done. Pushed 959ed171; CodeQL found no Python alerts. Next T012–T013: documentation and disabled parity, upgrade, rollback and teardown evidence. No activation.
- 2026-12-21 — resumed: T012 (automatic continuation 5)
- 2026-12-21 — implement session: T012–T013 (Phase 6: Cross-cutting verification)
- 2026-12-21 — T012: verify_docs passed (323 documents, 113 diagrams including configuration-guide-21); ci.py check 1,246 passed, 5 skipped. Traced unknown commit to receipt and immutable revision, pending delivery to bounded owner reload, neither to republish. Six focused recovery/privacy tests passed.
- 2026-12-21 — T013 SC-005: git diff 4dea47dd..e4114c90 clean across all 4 int environment files, 123 Terraform paths (including grants, stores, TTLs and defaults), dependency manifests and locks, image, settings, live startup and maintenance entry point. Same pytest entrypoint + live composition (49) and Chrome shell (6) cases passed on archived base and candidate with disposable doubles. Both shells retain notices and separate editor publications; no draft control, route, state registration, polling or additional client. Invalid required settings still refused.
- 2026-12-21 — T013: 12 synthetic stores (default/int role and TTL profiles × release/v2 × absent/malformed/attempted draft switches) serialized between separate 4dea47dd → e4114c90 → 4dea47dd processes running ordinary_publication_cycle. Stable fingerprints, R4 → R7 → R10, 4 → 8 → 12 audit records; no migration or intervening reset. Both traces: bootstrap active read + three creates, restart active/revision reads only; denial one audit, GET two reads, invalid zero, stale four reads, each graph/settings/maintenance publish five reads + one batch (create revision, conditional active/authority replacements) + one audit, maintenance no-op two reads. Zero marker probes. Verified all stores removed, clients closed and temporary trees including Reflex generated state removed. Management non-browser suite passed in ci.management workspace; ci.py check 1246 passed, 5 skipped. Synthetic only.
- 2026-12-21 — implementation complete
- 2026-12-21 — Convergence pass 1 at 56ec2a81: five enabled Chrome journeys passed. Two synthetic probes reproduced partial gaps. F1 (high, T014): a lost R2 publish response after an intervening R3 yielded DraftConflict despite an exact R2 receipt and consumed draft. F2 (medium, T015): merging a live rename reset an unchanged owner prompt edit timestamp. Appended Phase 7 within existing approval; no exposure or activation.
- 2026-12-21 — paused in converge after pass 1: Phase 6 complete; Phase 7 T014–T015 require a fresh implementation session, then rerun convergence. Main current at 4dea47dd. Synthetic only, no activation.
- 2026-12-21 — resumed: T014 (automatic continuation 6)
- 2026-12-21 — implement session: T014–T015 (Phase 7: Convergence)
- 2026-12-21 — T014: reproduced false 409 after R2 commit and intervening R3 with audit available and unavailable. Exact receipt plus verified batch snapshot now returns R2 without a borrowed ETag, recorded or pending, with R3 unchanged and no replay. Wrong receipt, absent revision and mismatched snapshot fail closed. 87 focused tests passed in the initialized isolated workspace; ci.py check 1,246 passed, 5 skipped.
- 2026-12-21 — T015: both failing tests reproduced the one-minute timestamp jump on an unrelated live rename. Rebase and reload now preserve one prompt marker and its time, a subsequent owner save advances it and reverting clears it. 54 focused tests, management non-browser suite and 11 Chrome checks (five enabled plus six disabled) passed in isolated workspaces. ci.py check 1,246 passed, 5 skipped. verify_docs passed: 323 documents, 113 diagrams.
- 2026-12-21 — implementation complete
- 2026-12-21 — Convergence pass 2 at d016b800: T014 and T015 closed both gaps; FR-001–009, nine scenarios, SC-001–003/005 and T001–T015 satisfied in the synthetic host. ci.py test passed (1,154 backend tests, management including browser); ci.py check, docs and 11 focused Chrome cases passed. No Python CodeQL alerts. Rechecked shared writers and disabled traces on this candidate: the T013 base → candidate → rollback evidence still applies; only isolated draft paths changed since that proof. Main 4dea47dd, no environment, infrastructure, dependency or shipped binding changes; disposable workspace cleanup verified. Independent PR reviews and CI still required. SC-004 and deferred decisions remain with #298 before activation or any affected live operation.
- 2026-12-21 — converged after 2 pass(es); tests green
- 2026-12-21 — review round 1: 0 applied, 0 rejected, 4 escalated
- 2026-12-21 — review round 3: 2 applied, 0 rejected, 0 escalated
- 2026-12-21 — review round 4: 0 applied, 0 rejected, 1 escalated (triage round limit reached)
- 2026-12-21 — review corrections (comment 7906425647): lost publish reply reauthorizes only; pending receipts delivered before expired-draft cleanup; discard restores only the agent's layout; pre-midnight views return 409 and reload; re-grant tests before and after expiry. Socket cleanup verified (contract test). r4998881802 needs new authority: awaiting design review, not implemented
- 2026-12-21 — FR-009 revised per the owner's design direction in [r5000020231](https://github.com/PerfectThymeTech/allegro/pull/290#discussion_r5000020231) on r4998881802. The synthetic host now attributes committed metadata without readers: at start, every 300 s and at teardown, with a global cap of 24 pending items and 503 before commit. Attempts are bounded to 2 s and passes to 60 s, including 12 s of overhead. Teardown fails and then disposes; expiry is unchanged, with at-risk or unavailable alerts. Because spec.md changed after implementation, clarify and every later gate are reset to pending and approved_by is cleared. The five review corrections at 30c1a8fa and #300 are kept. No code was changed or approved.
- 2026-12-21 — clarify round 2: 5 answered, 0 deferred. The owner's decisions in r5000020231 and the relayed 2026-12-21 decision are recorded as Session 2026-12-21: who attributes, the schedule and bounds, capacity, teardown, and expiry evidence. These are owner answers, not inferences, and they are clarification only, not approval.
- 2026-12-21 — clarify passed after 2 rounds: a fresh scan of the revised FR-009, US3 scenarios 3 and 4, the new edge case and SC-006 found no remaining questions. Checklist 16/16 revalidated. The at-risk horizon and overhead conditions are derived plan values, not open decisions.
- 2026-12-21 — plan updated: FR-009 synthetic host attribution recovery (300 s schedule, 24 global cap, 2 s attempts, 60 s passes), threat model delta, independent security review before approval, runbook and docs plan, 12 regression tests; no live worker, endpoint, grant or retention change
- 2026-12-21 — tasks updated: Phase 8 appended with 6 unchecked FR-009 tasks (T016-T021) gated on security review and approval; T001-T015 and existing prose unchanged
- 2026-12-21 — analyze pass 4: 9 question(s) posted from 11 verified findings (1 CRITICAL, 5 HIGH, 3 MEDIUM) on the FR-009 design at 2c2db53e. Next: answers, pass 5, then the independent FR-009 security review at the exact revision before the approval question. Nothing implemented.
- 2026-12-21 — spec.md changed for analyze pass 4 Q7 A (issuecomment-7913126359): committed retries are never refused for capacity or applied twice; clarify and later gates reset to pending
- 2026-12-21 — clarify round 3: 1 answered (analyze pass 4 Q7 A, recorded in Session 2026-12-21), 0 deferred
- 2026-12-21 — clarify passed after 3 round(s); fresh scan found no remaining questions
- 2026-12-21 — plan and tasks updated for analyze pass 4 answers (issuecomment-7913126359: Q1-Q4, Q6, Q8, Q9 A; Q5 B) and pass 5 F5 A, F6 A (issuecomment-7917280370); Q7 A recorded as clarification
- 2026-12-21 — analyze pass 5: 8 finding(s) posted as questions (2 HIGH, 6 MEDIUM; independent read-only review by Claude Opus 5.5, verified against code)
- 2026-12-21 — analyze pass 5 answered (Q1-Q8 A, https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7919040581): plan.md, data-model.md, research.md, quickstart.md and T016-T019 updated; tasks, analyze and approval reopened
- 2026-12-21 — tasks: T016-T019 updated for the pass 5 answers, all unchecked
- 2026-12-21 — analyze pass 6 at db91e20c: 2 HIGH and 4 MEDIUM findings (draft_api loops and locks, teardown clock driver, clock plumbing, draft_store teardown coverage, sink outage through teardown, spec teardown rule vs marker); round 6 questions posted
- 2026-12-21 — spec.md changed for analyze pass 6 Q6 A (issuecomment-7919638217): FR-009 teardown and SC-006 now pass a test that declares expected pending attribution; unknown counts always fail; alert and dispose in every case. Clarify and later gates reset to pending
- 2026-12-21 — clarify round 4: 1 answered (analyze pass 6 Q6 A, recorded in Session 2026-12-21 clarifications), 0 deferred
- 2026-12-21 — clarify passed after 4 round(s); fresh scan of the amended FR-009 teardown bullet and SC-006 found no remaining questions. Checklist 16/16 revalidated. The draft_api schedule narrowing (pass 6 Q1 A) is a plan decision, like pass 4 Q5 B
- 2026-12-21 — analyze pass 6 answers applied (Q1-Q6 A, issuecomment-7919638217): draft_api runs only teardown; teardown auto-advances the clock under a 10 s real-time harness watchdog; ManualClock plumbing in T018; draft_store finalizer teardown; sink.offline switch with named marked tests; plan, research, data-model, quickstart, T018 and T019 updated; plan and tasks done again
- 2026-12-21 — analyze pass 7 at 4f706a09: 0 blocking findings; 5 nonblocking notes. Corrected plan and T018/T019 wording (reopen() path, two more teardown_pending tests, watchdog example, draft_store builder, clock defaults) and recorded the notes in plan.md; tasks, analyze and approval reset to pending
- 2026-12-21 — tasks done again after the pass 7 corrections; T016-T021 unchecked
- 2026-12-21 — analyze pass 7 confirmed clean at 459a5d26 (0 blocking findings, delta recheck clean); analyze passed after 7 pass(es); waiting for the independent FR-009 security review, then approval
- 2026-12-21 — approval: approved by @marvinbuss for T016-T021 (FR-009 synthetic attribution recovery) at e6c62b25, https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7921021563, after the independent FR-009 security review (approve, no blocking defects, nonblocking notes N1-N10 as implementation guidance), https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7920526874. Synthetic host only.
- 2026-12-21 — review round 6: 0 applied, 0 rejected, 2 escalated
- 2026-12-21 — T016 done: pending index stores audit deadlines, prunes at floor(deadline) under the batch lock, global count, metadata-only snapshot (<=24, by deadline then operation), host_command bound to owner/actor/index digest, revision_metadata (id, createdAt, createdBy) without graph fetch. Review N8 applied as fail-closed hardening: index deadline must equal the stored audit_deadline. Focused tests: test_draft_recovery, test_drafts, test_audit_privacy (host read rejects expired/foreign/malformed) pass; one live-composition test fails locally on the unchanged baseline too (store_unavailable).
- 2026-12-21 — review round 7: 0 applied, 0 rejected, 1 escalated
- 2026-12-21 — review round 8: 0 applied, 0 rejected, 1 escalated
- 2026-12-21 — review E5001542274 applied (user decision): draft audit create must land before floor(now)+2, TTL = floor(deadline)-floor(now)-1, replay accepts expiry in [floor(deadline)-1, floor(deadline)]; regression: create crossing a store second acknowledges with unchanged expiry; T018 regression 9 (exactly 2 s left) stays satisfiable. Receipt acknowledgement TTL unchanged (not in decision).
- 2026-12-21 — review E4999951306 (user decision: apply) in a2ea3db7: update reconciles layout against the resolved graph, dropping or moving only deleted or moved nodes' positions; regressions test_update_drops_the_position_of_an_agent_the_draft_deleted (seeded legacy revision with positions; 422 before) and test_reconcile_reconciles_layout_only_for_deleted_or_moved_nodes; 161 draft tests pass
- 2026-12-21 — review round 9: 0 applied, 0 rejected, 1 escalated
- 2026-12-21 — review fixes E5005992644 (owner reads skip expired receipts) and acknowledgement expiry drift (non-extending deadline) in 9062ac73; regressions pass locally
- 2026-12-21 — review fix E5005847186 in 62385aa7: DraftAccess binds the synthetic authority's revocation to sessions.revoke_actor; revoke-regrant-old-session regression passes (old sessions now get 401 or 403, per plan)
- 2026-12-21 — T017 done in 06e4d789: global 24-receipt admission (shared locked check in SyntheticPartition and ContainerDouble), typed capacity error re-raised past publish/commit handlers, 503 configuration_unavailable + one overload alert, one editor message for any draft 503, docs; covers E5005502976. Focused tests: test_draft_state, test_drafts (contract), test_draft_recovery, test_configuration_persistence, test_configuration_draft, test_drafts (integration) pass; test_settings startup failures are pre-existing environmental.
- 2026-12-21 — review round 10: 0 applied, 0 rejected, 3 escalated (triage round limit reached)
- 2026-12-21 — review round 11: 0 applied, 0 rejected, 1 escalated (triage round limit reached)
- 2026-12-21 — review round 12: 0 applied, 0 rejected, 2 escalated (triage round limit reached)
- 2026-12-21 — T018 done (56bd6406): DraftRecovery host task built unstarted by compose_synthetic_drafts on one injected clock; metadata-only revision reads; 2 s attempts, 60 s passes, overrun/at_risk/unavailable alerts; DisposableAuditSink marker required (thread 5005503070). 60 recovery regressions pass; ruff and mypy clean. Merged origin/main beb80d51 cleanly.
- 2026-12-21 — review round 13: 0 applied, 0 rejected, 1 escalated
- 2026-12-21 — review round 14: 0 applied, 0 rejected, 2 escalated
- 2026-12-21 — review round 15: 0 applied, 0 rejected, 3 escalated (triage round limit reached)
- 2026-12-22 — T019 done at aade2d54: fixture recovery teardown, TeardownHarness, teardown_pending marker, regression 11, runbook and testing docs (threads 5008913983, 4998881802, 5006099385)
- 2026-12-22 — T020 done: regression 12 live parity and owner-read isolation
- 2026-12-22 — review round 16: 0 applied, 0 rejected, 2 escalated (triage round limit reached)
<!-- pragma: allowlist nextline secret -->
- 2026-12-25 — reassessment {"approval":"f2a12ffa49812671a11a7b8f5404cc79c7c6754e","changes":"Compared the synthetic-only specification, plan and T001-T013 approved at 8b45fce3 with the current branch: outcome, exclusions and isolation are unchanged; FR-009 recovery was added later under its own approval.","scope":{"repair":false,"expected":"In the synthetic test host, an editor resumes one private saved draft across both pages, undoes chosen changes, and reviews and publishes it together; every committed action is attributed even if the editor loses access. Shipped entry points behave exactly as before.","source":null,"impact":{"internalOnly":{"value":"no","fact":"Adds an owner-visible draft journey, a draft contract and stored records, exercised only by the synthetic test host."},"intentChanged":{"value":"yes","fact":"Issue 129 replaces two tab-local drafts with one saved draft per editor and environment."},"interaction":{"value":"yes","fact":"The shell shows a draft pill and one shared review dialog, and both editors show change markers."},"interface":{"value":"yes","fact":"Adds the internal /draft/v1 contract; no deployed route registers it."},"data":{"value":"yes","fact":"Adds draft, publication marker and command receipt records to the synthetic partition only."},"access":{"value":"yes","fact":"Adds owner-only draft authorization with immediate revocation in the synthetic authority; grants no new access."},"security":{"value":"yes","fact":"Ownership, session, CSRF and host recovery boundaries protect the draft path."},"privacy":{"value":"yes","fact":"Drafts hold prompts and settings; audit, alerts and logs carry metadata only."},"breaking":{"value":"no","fact":"Existing routes, publication and shell are unchanged when drafts are not composed, which is every shipped entry point."},"destructive":{"value":"no","fact":"Discard and publish delete only the owner's confirmed synthetic draft; no live or existing record is overwritten or removed."},"irreversible":{"value":"no","fact":"Nothing is written to live stores, so reverting the merge needs no migration or cleanup."}}},"snapshot":"snapshot:0a848cd342ae380bde7ffca83a309ef2442941cb250d45f6630e25374c6de92f"}
<!-- pragma: allowlist nextline secret -->
- 2026-12-25 — reassessment {"approval":"b76f3647743eb55173c44bc03a3f6372da5df4a0","changes":"Compared the FR-009 recovery specification, plan and T016-T021 approved at e6c62b25 with the current branch: specification, contract, model and task wording are identical; review corrections stay within that intent.","scope":{"repair":false,"expected":"In the synthetic test host, an editor resumes one private saved draft across both pages, undoes chosen changes, and reviews and publishes it together; every committed action is attributed even if the editor loses access. Shipped entry points behave exactly as before.","source":null,"impact":{"internalOnly":{"value":"no","fact":"Adds an owner-visible draft journey, a draft contract and stored records, exercised only by the synthetic test host."},"intentChanged":{"value":"yes","fact":"Issue 129 replaces two tab-local drafts with one saved draft per editor and environment."},"interaction":{"value":"yes","fact":"The shell shows a draft pill and one shared review dialog, and both editors show change markers."},"interface":{"value":"yes","fact":"Adds the internal /draft/v1 contract; no deployed route registers it."},"data":{"value":"yes","fact":"Adds draft, publication marker and command receipt records to the synthetic partition only."},"access":{"value":"yes","fact":"Adds owner-only draft authorization with immediate revocation in the synthetic authority; grants no new access."},"security":{"value":"yes","fact":"Ownership, session, CSRF and host recovery boundaries protect the draft path."},"privacy":{"value":"yes","fact":"Drafts hold prompts and settings; audit, alerts and logs carry metadata only."},"breaking":{"value":"no","fact":"Existing routes, publication and shell are unchanged when drafts are not composed, which is every shipped entry point."},"destructive":{"value":"no","fact":"Discard and publish delete only the owner's confirmed synthetic draft; no live or existing record is overwritten or removed."},"irreversible":{"value":"no","fact":"Nothing is written to live stores, so reverting the merge needs no migration or cleanup."}}},"snapshot":"snapshot:0a848cd342ae380bde7ffca83a309ef2442941cb250d45f6630e25374c6de92f"}
- 2026-12-25 — harness 2.0.0 migration: gates reopened for the sdd-scope record; finished tasks stay ticked
- 2026-12-25 — analyze pass 8: no findings; specification intent, contract, model and task wording match the clean pass 7, and the new evidence labels match the shipped dialog and its keyboard test. Agent decisions: none
- 2026-12-25 — Approval: [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-8075211934) approved implementation at f7b03274 on the harness 2.0.0 record (track high-risk), after clean analysis pass 8. It covers the scope facts in spec.md and the two secret-scan allowlist comments. Not included: shipped entry points, permissions, retention, live data, deployment or activation. Recorded under the user's standing instruction of 2026-12-25.
- 2026-12-25 — T021: verify_docs.py validated every document's links and fragments, and all 7 diagrams in the four FR-009 documents rendered; no documentation change was needed. The trace of a revoked owner's pending receipt holds: host delivery, or an at_risk alert, with no proof claimed after deletion. Foundation CI run 51840128955 at f7b03274 failed two test-only checks, one order dependent and one location dependent; both are corrected in a063cae3
