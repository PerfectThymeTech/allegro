# Tasks: Image audit fails on main: sqlite-libs 3.53.4-r0 HIGH CVEs in the Alpine base

**Input**: Design documents from `specs/101-fix-sqlite-image-cves/`

**Prerequisites**: plan.md, spec.md, research.md, quickstart.md

**Tests**: Required. The constitution (Principles IX and XII) needs a regression test that fails without
the fix, so T001 is written and seen failing before T002.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: The user story the task belongs to (US1, US2, US3)

## Phase 1: Regression test first (User Story 3, Priority: P2)

**Goal**: A static test that fails for every scanned stage without the `sqlite-libs` upgrade (FR-003, SC-004).

- [X] T001 [US3] Add `test_python_alpine_stages_upgrade_patched_sqlite_libs` to `code/tools/tests/test_static_checks.py`, parametrized over `("backend/Dockerfile", -1)`, `("management/Dockerfile", 2)` and `("management/Dockerfile", -1)`, asserting `["apk", "add", "--no-cache", "--upgrade", "sqlite-libs>=3.54.1-r0"]` is among the stage's `apk` installs; run it and confirm all 3 cases fail before T002

**Checkpoint**: 3 failing test cases.

---

## Phase 2: Upgrade sqlite-libs in every scanned stage (User Stories 1 and 2, Priority: P1) 🎯 MVP

**Goal**: The scanned images carry `sqlite-libs` 3.54.1-r0 or later and the image audit passes (FR-001, FR-002, FR-004, FR-005).

- [X] T002 [P] [US1] In `code/backend/Dockerfile` final stage, after the `krb5-libs` upgrade, add the CVE explanation and removal guidance: remove the upgrade only after verifying a newly pinned base already contains `sqlite-libs` 3.54.1-r0 or later; add `RUN apk add --no-cache --upgrade 'sqlite-libs>=3.54.1-r0'`
- [X] T003 [P] [US1] In `code/management/Dockerfile`, add the same comments and `RUN` line after the `krb5-libs` upgrade in both the `build` stage and the final stage
- [X] T004 [US1] Run the T001 test (3 passed) and the tool checks: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `... ci.py test` (depends on T001 to T003)
- [X] T005 [US1] Build the three scanned images locally exactly as `audit_images()` does (`docker build code/backend`, `docker build code/management`, `docker build --target build code/management`) and scan each with Trivy 0.76.2 (`--scanners vuln --severity HIGH,CRITICAL`, the CI scanner digest; see quickstart step 3); record in the ledger that each reports `sqlite-libs` 3.54.1-r0 or later and 0 HIGH or CRITICAL findings (SC-001); confirm `code/dependency-mirror-gaps.yaml` is unchanged (SC-003). The full `audit_dependencies.py --images` run stays in CI (T008) (depends on T002, T003)

**Checkpoint**: Regression test green; local image scan clean.

---

## Phase 3: Documentation (Principle III)

**Goal**: The maintained docs describe the upgrade, its reason and its removal condition (FR-006).

- [X] T006 [P] Update `docs/containers.md` to list `sqlite-libs` (3.53.4-r0 in the pinned base, upgraded to 3.54.1-r0) and say to remove the upgrade only after verifying a newly pinned base already contains 3.54.1-r0 or later
- [X] T007 [P] Update the dated paragraph in `docs/security.md` with the 2026-12-09 image-scan failure, CVEs, upgrade and clean local Trivy result, and the same verified-base removal condition
- [X] T009 Add a separate parametrized static check in `code/tools/tests/test_static_checks.py` for the removal guidance immediately adjacent to the upgrade in all three scanned stages (FR-004); leave T001 unchanged

---

## Phase 4: Verify on CI (User Stories 1 and 2)

- [X] T008 [US1] Confirm on this pull request that Foundation CI's **Linux image health and browser smoke** and **Project checks** pass (SC-002); if a different HIGH or CRITICAL finding appears, stop and ask a person instead of widening the fix

## Phase 5: Scan the actual smoke images (after renewed approval)

- [X] T010 [US1] First add stubbed Docker tests in `code/tools/tests` that fail without the fix: both actual smoke-built images (including the management `PUBLIC_API_URL` build) are scanned before removal; scanner non-zero exit, reported vulnerabilities, and reports without results fail the run and still clean up images; smoke and audit use identical scanner arguments (FR-007, SC-005).
- [X] T011 [US1] Share one image scan helper between `code/tools/scripts/test_images.py` and `code/tools/scripts/audit_dependencies.py` without a circular import; preserve the pinned scanner, vulnerability settings, HIGH/CRITICAL exit policy, JSON validation and owned-resource cleanup; scan both smoke-built images before removal (FR-007).
- [X] T012 [US1] Update `docs/testing.md` to describe the actual smoke-image scans, failure policy, and cleanup (FR-007).
- [X] T013 [US1] Run the touched tests and Ruff on touched Python files; after pushing, confirm Foundation CI's **Linux image health and browser smoke** and **Project checks** pass with the new smoke scans (SC-002, SC-005).

## Dependencies & Execution Order

- T001 first (test-first), then T002 and T003 in parallel, then T004 and T005.
- T006 and T007 are independent of each other and can run any time after T002 and T003.
- T009 guards the guidance in T002 and T003.
- T008 records the earlier CI run; T013 requires a fresh run after T010–T012.
- T010 precedes T011 (test-first); T012 accompanies the implementation; T013
  verifies all three after they are pushed.

## Requirement coverage

| Requirement | Tasks |
| --- | --- |
| FR-001 | T002, T003, T005 |
| FR-002 | T005, T008 |
| FR-003 | T001, T004 |
| FR-004 | T002, T003, T009 |
| FR-005 | T002, T003 (only the upgrade lines change), T005 |
| FR-006 | T006, T007 |
| FR-007 | T010, T011, T012, T013 |
| SC-001 | T005 |
| SC-002 | T008, T013 |
| SC-003 | T005 |
| SC-004 | T001 |
| SC-005 | T010, T011, T013 |

## Phase 6: Convergence

- [X] T014 Preserve smoke image build errors when the scan cache has not been created, with regression tests for build failures and scan-cache cleanup (plan: smoke image scanning failure behavior, partial).
- [X] T015 Add independent static checks for the vulnerable-base explanation next to each SQLite upgrade and the upgrade, reason, and verified-base removal condition in both maintained docs; qualify the initial implementation history entry as T001–T009.
- [X] T016 Validate each Trivy result entry has a non-empty string `Target` and permits `Vulnerabilities` only when absent, null, or a list; match the clean fixture to Trivy 0.76.2 output and cover malformed entries in both smoke and audit tests.
- [X] T017 Scan each smoke and audit image immediately after building; test first-scan and later-build failures, scanning before removal, and cleanup.
- [X] T018 Require an Alpine OS-package result in each scan report while accepting clean omitted or null vulnerabilities and rejecting findings in any result.
- [X] T019 Attempt all smoke image and cache removals independently, preserving the original error and reporting cleanup failures; add regression tests.
- [X] T020 Create the smoke and audit scan caches before building, and test cache-creation failures and build cleanup.
- [X] T021 Isolate malformed Trivy result fixtures so each exercises its intended validation guard.
- [X] T022 Update smoke-scan documentation for cache and scan ordering, report validation, and cleanup failures.
