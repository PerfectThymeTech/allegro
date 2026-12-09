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

## Dependencies & Execution Order

- T001 first (test-first), then T002 and T003 in parallel, then T004 and T005.
- T006 and T007 are independent of each other and can run any time after T002 and T003.
- T009 guards the guidance in T002 and T003.
- T008 runs last, after everything is pushed.

## Requirement coverage

| Requirement | Tasks |
| --- | --- |
| FR-001 | T002, T003, T005 |
| FR-002 | T005, T008 |
| FR-003 | T001, T004 |
| FR-004 | T002, T003, T009 |
| FR-005 | T002, T003 (only the upgrade lines change), T005 |
| FR-006 | T006, T007 |
| SC-001 | T005 |
| SC-002 | T008 |
| SC-003 | T005 |
| SC-004 | T001 |
