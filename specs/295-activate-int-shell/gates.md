---
feature: 295-activate-int-shell
issue: 295
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 2
converge_gap_passes: 0
review_rounds: 0
updated: 2026-12-21
---

# Gate ledger: 295-activate-int-shell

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

- 2026-12-20 — clarify round 1: 2 questions posted (approved layout and scope of int-only distribution); no implementation or live authorization
- 2026-12-21 — clarify round 1: 2 answered, 0 deferred. [PR #296 comment](https://github.com/PerfectThymeTech/allegro/pull/296#issuecomment-7897122381) confirms Q1 A and Q2 A; no implementation or live authorization.
- 2026-12-21 — clarify passed after 1 round; fresh scan found no remaining questions. Checklist 16/16. Approval remains pending.
- 2026-12-21 — plan created: compact track, management selector and isolated exports, no approval or live action. Proof and owner handoff in quickstart.md and contracts/release.md.
- 2026-12-21 — tasks created: five ordered test-first pushes covering FR-001–007; no implementation started.
- 2026-12-21 — analyze passed after 1 pass; waiting for approval of design ebec4ae. FR-001–002: T001/T002/T004; FR-003–005: T001/T003/T004; FR-006–007: T002/T005. All 5 tasks mapped, both configuration fields covered by T002. No unresolved findings, accepted risks or deferred reviews. No authorization to implement or roll out.
- 2026-12-21 — Approved for implementation by @marvinbuss in [PR #296](https://github.com/PerfectThymeTech/allegro/pull/296#issuecomment-7897353993): spec, compact plan and T001–T005 at ebec4aeb7f2a2185418e392d8151981c07efbdd9. One image, legacy by default, int-only opt-in. [Open rollout handoff #297](https://github.com/PerfectThymeTech/allegro/issues/297) for FR-006/007; no live work, access changes, deployment, activation or merge.
- 2026-12-21 — implement session: T001 (Phase 1: Setup — one image)
- 2026-12-21 — T001: first reproduced missing packaging and a conflicting Reflex workspace. Final ci.py quick and 24 startup tests passed. test_images.py passed (4 browser/host checks including 360, 768 and 1440 px; 5 image tests). Both route inventories present; default legacy rejected inactive page, metadata, JS and gzip requests with 404. audit_dependencies.py --images passed with two existing approved minimatch mirror gaps; 3 images, zero high/critical findings. Signed-in and reverse-selection proof remains in T003/T004. No environment change or live verification.
- 2026-12-21 — paused after T001: Phase 1 done (32e6b23). Resume T002 with the existing approval. Rollout and verification remain separate in [#297](https://github.com/PerfectThymeTech/allegro/issues/297).
- 2026-12-21 — resumed: T002, matched management release
- 2026-12-21 — implement session: T002 (Phase 2: Foundation — matched release)
- 2026-12-21 — T002: reproduced selector, drift and registry override failures before fixes. Verified matched export/factory identity and rejection of mixed reviews before Azure clients. Passed ci.py quick, 170 focused management and 249 tooling tests, validate_environment.py (existing open-range warning), verify_terraform.py check (85 tests and configuration scan), Ruff, mypy and strict module checks. Linux image smoke passed (4 browser/host, 5 image tests). No checked-in environment changes or live actions; selected signed-in journeys and full image matrix remain T003/T004.
- 2026-12-21 — paused after T002: Phase 2 done (77deeb8). CodeQL: zero Python alerts. Resume T003 for signed-in navigation and privacy proof. [Rollout and verification #297](https://github.com/PerfectThymeTech/allegro/issues/297) remains open; no live authorization.
- 2026-12-21 — resumed: T003, signed-in navigation and privacy proof
- 2026-12-21 — implement session: T003 (Phase 3: US1 — navigate the preview)
- 2026-12-21 — T003: 50 tests passed across the two affected modules. The synthetic INT factory with fake Azure clients checked all role combinations, tester-only policy, denied reads and page-view privacy. Browser checks covered the five destinations and bookmarks, exact login returns, public HTML and URLs, Profile, sign-out, expiry and keyboard navigation in both themes including the 360 px header. ci.py test passed, as did Ruff and verify_docs.py (323 documents, 111 Mermaid diagrams). Synthetic proof only; packaged image matrix and owner handoff remain T004/T005.
- 2026-12-21 — paused after T003: Phase 3 done (97de499). Resume T004 to check packaged frontend isolation and rollback. [Rollout and verification #297](https://github.com/PerfectThymeTech/allegro/issues/297) remains open. No live changes.
- 2026-12-21 — resumed: T004, packaged release isolation and rollback
- 2026-12-21 — implement session: T004 (Phase 4: US2 — protect the working release)
- 2026-12-21 — T004: test_images.py passed Linux scans, offline startup, 4 browser checks and 6 image tests. One image ran legacy → synthetic INT v2 → restored legacy with network-isolated test doubles, real startup selection, factory and sign-in. Direct and alias responses, metadata and gzip variants matched the active export before and after login. Wrong target, empty tenant, swapped metadata, damaged HTML, mixed factory and both stale review directions failed while a legacy server stayed ready. ci.py test (including browser rollback), 37 scan-harness tests and pre-commit checks passed. Owned Docker resources removed; no live action.
- 2026-12-21 — paused after T004: Phase 4 done (886ec5c6). Resume T005 for the runbook, publisher checks and owner handoff. [Rollout and verification #297](https://github.com/PerfectThymeTech/allegro/issues/297) remains open. No deployment or activation.
- 2026-12-21 — resumed: T005, owner checkpoints and activation handoff
- 2026-12-21 — implement session: T005 (Phase 5: Cross-cutting verification and handoff)
- 2026-12-21 — T005: Documented FR-006/007 and SC-003 owner checks and whole-release recovery. verify_docs.py passed (323 documents, 111 diagrams), ci.py check passed (1247 tests, 7 skipped), ci.py e2e and 10 fingerprint tests passed. No environment diff against main. Before merge, record named owners and the implementation revision in [open handoff #297](https://github.com/PerfectThymeTech/allegro/issues/297), require Project checks, scans and both independent reviews, and verify publisher provenance, integrity, pre-write scans, exclusive immutable writes and holds. Cross-ref writes are not atomic. No live action or authorization.
- 2026-12-21 — implementation complete
- 2026-12-21 — converged after 1 pass(es); tests green. Checked FR-001–007, SC-001–003, seven scenarios, all five tasks and three plan areas at 3478bfba; no implementation gaps. ci.py test, test_images.py (4 browser and 6 image tests) and verify_terraform.py check (85 tests and configuration scan) passed alongside T005 checks. Independent reviews, required CI and publisher controls remain pre-merge requirements. [Handoff #297](https://github.com/PerfectThymeTech/allegro/issues/297) remains open; no live verification.
- 2026-12-21 — review fix (live.py:270 thread, triage 4999113693): 5e7cd272 makes build_live_management refuse any supplied registry that is not the frozen settings.release_registry() selection (StartupError settings_invalid before Azure clients open), including the implicit legacy default with doubles; old code failed [None-V2-doubles]; 6 mismatch + 12 matching contract cases pass; merged main 598b3461 as 3ff80e3b
- 2026-12-21 — evidence on 3ff80e3b: targeted management 505/505, browser test_frame 38/38, tools 1241 passed (2 timing failures pass in isolation), uv lock --check x4, validate_environment, terraform structure, product name and verify_docs (333 docs, 111 diagrams) pass; backend unchanged vs main: 1 subprocess-timeout test under host load left to CI; full ci.py test/check and e2e not completed locally
- 2026-12-21 — publication guards: chained pre-commit and listener accepted 5e7cd272 and rejected a private-origin probe; pre-push rejected a dangling probe commit; no environment change, no activation
- 2026-12-21 — converged after 2 pass(es); tests green
