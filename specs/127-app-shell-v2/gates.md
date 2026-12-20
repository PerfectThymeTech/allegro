---
feature: 127-app-shell-v2
issue: 127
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
converge_passes: 1
converge_gap_passes: 0
review_rounds: 0
updated: 2026-12-18
---

# Gate ledger: 127-app-shell-v2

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

- 2026-12-18 — Specified the Standard-track shell for #127 under #176 (2026-12-15); existing role policy unchanged. Tenant display label unresolved. No deployment or activation authorized.
- 2026-12-18 — clarify round 1: 2 questions posted (responsive layout and integration tenant display name)
- 2026-12-18 — clarify round 1: 2 answered, 0 deferred by @marvinbuss (https://github.com/PerfectThymeTech/allegro/pull/282#issuecomment-7849929130). Q1 A: keep environment and page visible; Q2 A: no int label or activation here. Not implementation approval.
- 2026-12-18 — clarify passed after 1 round; fresh scan found no remaining questions. Checklist 12/12; visual structure confirmed; synthetic tests only. Environment owner supplies reviewed name separately before activation.
- 2026-12-18 — plan created: Standard under Constitution v7, matched legacy export and server by default, isolated v2 fixture and no int binding. No trust, live operations or Enhanced deferrals.
- 2026-12-18 — tasks created: T001–T012, including test-first checks for both shell versions, paired settings-contract updates and rollback. Model field references checked.
- 2026-12-18 — analyze passed after 1 pass; waiting for approval. Design 4a5ef87: 13/13 FRs and 5/5 SCs mapped across T001–T012; 16/16 model fields cited. Checked each push against Project checks, companion tests and v7. Checklist 12/12; no findings, accepted risks or review deferrals. Implementation and activation not approved.
- 2026-12-18 — approved for implementation by @marvinbuss (https://github.com/PerfectThymeTech/allegro/pull/282#issuecomment-7850345907): spec, plan and T001–T012 at 4a5ef873c3d22fed92c85704170a33babff69668. Isolated build and tests only; preserve permissions, session privacy, accessible responsive navigation and rollback. Keep legacy active and int tenant label unset. No deployment, activation or merge.
- 2026-12-18 — implement session: T001 (Phase 1: Setup)
- 2026-12-18 — T001: against unchanged application caef744, all three targeted management modules, Ruff check and format, and ci.py quick passed offline. Pinned legacy export order and titles, exact non-cacheable session fields on read and extension, return filtering, page events and startup acceptance of the unbound fingerprint. No production or environment changes.
- 2026-12-18 — paused after T001: Phase 1: Setup done
- 2026-12-18 — resumed: T002
- 2026-12-18 — implement session: T002–T003 (Phase 2: Foundational prerequisites)
- 2026-12-18 — T002: new frame tests failed before the registry, then passed for both projections. Strict module reachability initially rejected a test-only import, so wired the existing security.py route and access helpers to the legacy projection now (T006 still handles explicit version selection). No policy or default change. ci.py quick, Ruff, management mypy and strict module checks passed.
- 2026-12-18 — T003: initial management, parity, validation, drift and mock composition tests failed before binding and passed afterward. Legacy retained the unbound fingerprint with absent, complete or malformed inputs. Each changed candidate label invalidated review. Management-only synthetic binding; no checked-in environment, runtime setting or image changed. ci.py quick and check passed (1,242 tools tests passed, 5 skipped); verify_terraform.py check passed (81 native tests, configuration scan enabled). Links validated across 283 documents; no diagram changes. No live actions.
- 2026-12-18 — paused after T003: Phase 2: Foundational prerequisites done
- 2026-12-18 — resumed: T004
- 2026-12-18 — implement session: T004–T005 (Phase 3: US1 — Identify the deployment)
- 2026-12-18 — T004: six new cases failed without explicit registry selection. Passed 135 targeted tests, ci.py quick and test (including management browser tests), Ruff, management mypy and strict module checks. Synthetic live composition uses the same selection in live.py before fingerprint verification and client creation. Two reviewed v2 apps and one legacy app retained distinct profiles. Reads and renewal add labels only after authentication; logout revokes access. Release and int remain unchanged.
- 2026-12-18 — T005: six failing cases now pass for neutral candidate home, no static deployment values, legacy health-only mode and all five frame metadata bindings. Compiled the isolated home with Reflex. Replaced literal type and radius values caught by the quick gate with shared tokens. Frame and theme unit modules, ci.py quick, legacy browser test_frame.py, Ruff, management mypy and strict module checks passed. T006 wires the remaining routes; T008 exercises actual v2 sign-in, updated labels and cleanup.
- 2026-12-18 — paused after T005: Phase 3: US1 — Identify the deployment done
- 2026-12-18 — resumed: T006
- 2026-12-18 — implement session: T006–T008 (Phase 4: US2 — Reach authorized destinations)
- 2026-12-18 — T006: five new failing tests now pass. Verified exact selected returns and callback, ignored unknown IDs, fixed aliases without probes, scoped page events, and denied browser data (403). Lazy registry bindings preserve pre-fork state registration and existing content. Passed 207 targeted tests, ci.py quick and test, isolated Reflex compilation of 11 candidate routes, Ruff, management mypy and strict module checks.
- 2026-12-18 — T007: failing navigation and badge tests now pass. Group and link gates follow permitted IDs. Overview cards use the T006 projection. Shared count-badge classes support accessible per-session values; denied pages skip providers, and renewal, invalid results and failures leave no stale badge. Passed targeted unit tests, isolated compilation, ci.py quick, Ruff, management mypy and strict module checks.
- 2026-12-18 — T008: four new browser cases failed before fixture selection and passed after aligning compile, serve, session, telemetry and login with the selected registry. Chromium verified all five bookmarks and page destinations, allowed and denied callbacks, 403 data refusal, filtered cards, badge success/absence/failure, display privacy and expiry. The fixture refuses live mode. Ruff, ci.py frontend and ci.py test passed serially (1,154 backend tests with one socket-blocking warning; management suite passed). Legacy remains the default and int is unbound.
- 2026-12-18 — paused after T008: Phase 4: US2 — Reach authorized destinations done
- 2026-12-18 — resumed: T009
- 2026-12-18 — implement session: T009–T010 (Phase 5: US3 — Responsive navigation and account)
- 2026-12-18 — T009: reproduced missing account controls before implementation. Six isolated frame journeys passed, including long names, initials, role words, menu and dialog keyboard focus, protected sign-out, expiry, renewal, same-user draft recovery and the test-left notice. Legacy Profile and Settings retained. ci.py test passed (1,154 backend tests, existing socket warning; management suite passed), as did Ruff, management mypy and strict module checks.
- 2026-12-18 — T010: reproduced missing header slots and v2 padding, offscreen Menu after scrolling and lost Profile focus across a resize. 997 targeted checks passed after fixes: both themes, contrast, skip, keyboard and tooltips, 1440/1181/1180/1100/768/767/360 px, long tenant, rail and Menu, focus restoration and layout contracts. ci.py test passed (1,154 backend tests with the existing socket warning; management suite passed). Ruff, management mypy and strict module checks passed. No activation.
- 2026-12-18 — paused after T010: Phase 5: US3 — Responsive navigation and account done
- 2026-12-18 — resumed: T011
- 2026-12-18 — implement session: T011–T012 (Phase 6: Cross-cutting verification)
- 2026-12-18 — T011: Documented shipped and isolated routes, role checks, session and keyboard behavior, page IDs, rollback and the fixture tests. Configuration, endpoint and community procedures still use the active routes. verify_docs.py passed: 283 documents, 111 Mermaid diagrams rendered.
- 2026-12-18 — T012: Verified 40792d6 plus the T012 tests against T001. Legacy ignores absent, incomplete, invalid or complete labels. The candidate review cannot authorize a legacy rollback. Export routes and titles match again after restoration; the same tab returned from Channels to Settings with legacy page probe, profile fields, navigation and tester denial (403). The image export defaults to LEGACY and no checked-in environment binds shell_v2.
- 2026-12-18 — T012 checks passed: entrypoint and browser rollback, ci.py quick, check (1,242 tools passed, 5 skipped), frontend, test (1,154 backend with the existing socket warning; management passed), e2e (6 passed), verify_terraform.py check (81 native tests plus scan) and test_images.py (both Linux images, offline startup, login at 360/768/1440 and start address). Fresh head CI, publication safeguards and independent code and spec reviews remain required. No deployment, activation or live checks.
- 2026-12-18 — implementation complete
- 2026-12-18 — Convergence pass 1 on ca2882f: FR-001–013, SC-001–005, all eight story scenarios, six plan areas and T001–T012 checked against implementation, tests, docs and Constitution v7. No gaps. Repeated ci.py check and quick passed; full tests, frontend, e2e, image, Terraform and documentation evidence above applies unchanged. Independent checks and reviews remain separate.
- 2026-12-18 — converged after 1 pass(es); tests green
