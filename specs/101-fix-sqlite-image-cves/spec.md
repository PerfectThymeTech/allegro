# Feature Specification: Image audit fails on main: sqlite-libs 3.53.4-r0 HIGH CVEs in the Alpine base

**Feature Branch**: `copilot/fix-image-audit-failure`

**Created**: 2026-12-09

**Issue**: #101

**Status**: Draft

**Restores**: FR-038 of `specs/004-int-environment-setup` (image publishing includes a vulnerability scan of every image) and the required CI image audit.

**Input**: User description: "Issue #101: [Bug]: Image audit fails on main: sqlite-libs 3.53.4-r0 HIGH CVEs in the Alpine base"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Pull requests can merge again (Priority: P1)

A maintainer opens or updates any pull request. The required Foundation CI job
**Linux image health and browser smoke** audits the dependencies and the actual
runtime and build images. Today the image vulnerability scan fails because the
pinned Python Alpine base ships `sqlite-libs` 3.53.4-r0 with three HIGH CVEs
(CVE-2026-119373, CVE-2026-119374, CVE-2026-119379, fixed in 3.54.1-r0), so
`Project checks` fails and nothing can merge. After the fix, the scan reports
no HIGH or CRITICAL findings and the job passes.

**Why this priority**: Every pull request, including PR #99 (issue #98), is
blocked until this job passes.

**Independent Test**: Build the three scanned images (runtime, management,
and the management `build` target) and scan them with the same scanner and
severity threshold as CI; the scan finds no HIGH or CRITICAL vulnerability, and
the CI job passes on this pull request.

**Acceptance Scenarios**:

1. **Given** the images built from this branch, **When** the image audit
   scans the runtime image, **Then** it reports `sqlite-libs` at 3.54.1-r0 or
   later and no HIGH or CRITICAL finding.
2. **Given** the images built from this branch, **When** the image audit
   scans the management image and the management `build` target, **Then** each
   reports `sqlite-libs` at 3.54.1-r0 or later and no HIGH or CRITICAL finding.
3. **Given** this pull request, **When** Foundation CI runs, **Then** the
   job **Linux image health and browser smoke** and `Project checks` pass.
4. **Given** either image built for the CI smoke run, **When** it is scanned
   before removal, **Then** a HIGH or CRITICAL finding or incomplete report
   fails the run.

---

### User Story 2 - Image publishing is unblocked (Priority: P1)

The **Publish Images** workflow scans every image before publishing it
(FR-038 of `specs/004-int-environment-setup`). It uses the same scan, so it
can publish again once the images carry the fixed `sqlite-libs`.

**Why this priority**: No image can be published until the scan passes.

**Independent Test**: The same scan as User Story 1, which is the gate that
Publish Images applies.

**Acceptance Scenarios**:

1. **Given** the fix is merged, **When** Publish Images scans the images,
   **Then** the scan passes without any new vulnerability exception.

---

### User Story 3 - The fix can't silently regress (Priority: P2)

A contributor later edits a Dockerfile and drops the `sqlite-libs` upgrade
from a scanned stage. A fast static test fails and names the stage, before any
image is built.

**Why this priority**: The image scan needs Docker and minutes per image; the
static test catches the regression in the regular tool test suite, as the
existing `krb5-libs` and BusyBox tests do.

**Independent Test**: Remove the upgrade from one scanned stage; the new test
fails for that stage and passes again when the upgrade is restored.

**Acceptance Scenarios**:

1. **Given** a scanned Python Alpine stage without the `sqlite-libs` upgrade,
   **When** the tool tests run, **Then** the regression test fails for that
   stage.
2. **Given** every scanned stage with the upgrade, **When** the tool tests
   run, **Then** the regression test passes.

---

### Edge Cases

- The Alpine package repository no longer offers a `sqlite-libs` version that
  satisfies the minimum: the image build fails loudly instead of producing an
  image with the vulnerable version.
- The pinned base is later rebuilt with the fixed `sqlite-libs`: the upgrade
  becomes a no-op, and the Dockerfile comment says it can then be dropped.
- The backend `build` stage isn't scanned and isn't shipped; it doesn't need
  the upgrade.
- A smoke-image scan fails or returns an empty report: the run fails and
  still removes the images it built.

## Clarifications

### Session 2026-12-09

- Q: How should SC-002 handle the CI job passing "on `main` after merge", which can't be verified before merge? → A: Reword SC-002 to "passes on this pull request"; the maintainer confirms the next `main` run after merging.
- Q: Which local image check must T005 require before relying on CI? → A: A local Trivy 0.76.2 scan (HIGH, CRITICAL) of all three images: backend, management, and the management `build` target; the full `audit_dependencies.py --images` run stays in CI.
- Q: How should CI smoke images satisfy Constitution XV's image-scan condition? → A: Scan each actual smoke-built image with the same vulnerability policy as the image audit, fail on findings or an incomplete report, and remove images even on failure.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Every Python Alpine stage that the image audit scans (the
  runtime image's final stage, the management image's final stage, and the
  management `build` stage) MUST install `sqlite-libs` at version 3.54.1-r0
  or later, following the existing `krb5-libs` upgrade pattern.
- **FR-002**: The image audit MUST report no HIGH or CRITICAL vulnerability
  in any scanned image, with the scanner, its version, its severity threshold
  and the exception list (`code/dependency-mirror-gaps.yaml`) unchanged.
- **FR-003**: A regression test in the tool test suite MUST fail when any
  scanned stage lacks the `sqlite-libs` upgrade, and pass when all have it.
- **FR-004**: Each Dockerfile MUST explain, next to the upgrade, why it exists
  (the pinned base ships `sqlite-libs` 3.53.4-r0 with HIGH CVEs) and when to
  drop it (once the pinned base ships the fixed version).
- **FR-005**: The fix MUST NOT bump the base-image digest or change any other
  dependency unless that change is needed for FR-002.
- **FR-006**: The maintained documentation that lists the base-package
  upgrades (`docs/containers.md` and `docs/security.md`) MUST describe the
  `sqlite-libs` upgrade, its reason and its removal condition (constitution
  Principle III).
- **FR-007**: CI MUST scan each actual smoke-built runtime and management
  image for HIGH and CRITICAL vulnerabilities before removal, using the same
  scanner and policy as the image audit. A scanner failure, any reported
  vulnerability, or a report without results MUST fail the smoke run; built
  images MUST still be removed on failure.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The scan of each of the 3 scanned images finds 0 HIGH and 0
  CRITICAL vulnerabilities.
- **SC-002**: The required job **Linux image health and browser smoke**, and
  therefore `Project checks`, passes on this pull request.
- **SC-003**: The vulnerability exception list has the same entries before and
  after the fix (0 added).
- **SC-004**: Removing the upgrade from any one of the 3 scanned stages makes
  exactly that stage's regression test case fail.
- **SC-005**: Automated tests verify both smoke-built images are scanned before
  removal with the audit's scanner settings, and that scanner failure, reported
  vulnerabilities and reports without results fail the run with image cleanup.

## Assumptions

- The three CVEs are the only new HIGH or CRITICAL findings: the issue
  confirmed this by scanning the last published images with the same scanner,
  and a local scan of the backend image built from `main` on 2026-12-09 found
  only these three.
- Alpine 3.24's `main` repository publishes `sqlite-libs` 3.54.1-r0
  (confirmed in its package index on 2026-12-09).
- The `minimatch` exceptions that expire on 2026-12-14 are out of scope.
- This bug blocks PR #99 (issue #98), which merges after this fix.
- After merging, the maintainer confirms that the next Foundation CI run on
  `main` passes **Linux image health and browser smoke**; this is outside the
  pull request's success criteria because it can't be verified before merge.
