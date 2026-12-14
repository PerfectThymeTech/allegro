# Feature Specification: int image copy runbook steps fail with a package mirror and a temporary Docker config

**Feature Branch**: `copilot/fix-98260977-1430241032-64228750-a7e1-4b2e-99f2-553958d9fdc1`

**Created**: 2026-12-14

**Issue**: #113

**Status**: Draft

**Restores**: FR-010 of `specs/098-fix-image-publish-path` (the one-time copy of int's pinned tag is run from a
version-controlled, tested script whose runbook documents rights, inputs, failures and recovery), so that its
documented steps work as written on a maintainer workstation.

**Input**: User description: "Issue #113: [Bug]: int image copy runbook steps fail with a package mirror and a
temporary Docker config"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run the copy script on a workstation that uses the package mirror (Priority: P1)

A maintainer follows [One-time copy of the int tags](../../docs/runbooks/image-publishing.md#one-time-copy-of-the-int-tags)
on a workstation configured with the documented package mirror (`docs/development-setup.md`). Today the documented
`--locked` invocation is refused by the package manager because the lock names the public index, so the maintainer
has to improvise an unpinned command. After the fix, the runbook gives an invocation for mirror workstations that
uses the same locked, hash-checked tools environment as the rest of the development setup, and says when the
plain locked invocation is the right one (CI or the public registry).

**Why this priority**: Without a working command, the copy (and any future rerun or recovery) depends on
undocumented workarounds that bypass the lock.

**Independent Test**: On a workstation with the mirror configured, prepare the tools environment as documented and
run the documented preview command; it starts the script (and reaches its first registry lookup) instead of failing
on the lock. Without a mirror, the plain locked command still works.

**Acceptance Scenarios**:

1. **Given** a workstation whose package index points at the documented mirror, **When** the maintainer runs the
   runbook's preparation and preview commands as written, **Then** the script runs with the dependency versions of
   the tools lock, without rewriting any lock file.
2. **Given** a workstation or CI runner that uses the public registry, **When** the maintainer runs the locked
   command, **Then** it works as before, and the runbook says that this is the case in which it applies.

---

### User Story 2 - Sign in briefly without hiding Buildx or the active Docker context (Priority: P1)

The runbook asks for a short-lived, ephemeral Docker sign-in. A maintainer who points Docker at a new, empty
configuration directory also hides the Docker CLI plugins (Buildx) and the active Docker context, so the script's
inspection fails and the preview or `--apply` stops with `inspection_inconclusive` and no hint of the cause. After
the fix, the runbook describes a short-lived sign-in that keeps Buildx and the active context available, keeps the
credential out of the repository and off persistent plain-text storage, and removes the sign-in and the temporary
configuration afterwards. It also adds a quick check that Buildx is available before the preview.

**Why this priority**: The copy (and any recovery rerun) fails closed at the first step otherwise; the maintainer
can't tell a missing tool from a registry answer.

**Independent Test**: Follow the runbook's sign-in steps on a workstation with Docker Desktop; the Buildx check
prints a version, the preview runs, and after sign-out the temporary configuration is gone and the registry
credential is no longer stored.

**Acceptance Scenarios**:

1. **Given** the runbook's temporary sign-in steps, **When** the maintainer runs the Buildx check, **Then** it
   succeeds in the temporary configuration before any preview.
2. **Given** the temporary configuration, **When** the maintainer runs the preview, **Then** the script reaches the
   registry with the active Docker context and the short-lived credential.
3. **Given** the copy is finished or abandoned, **When** the maintainer follows the clean-up step, **Then** the
   registry sign-in is removed and the temporary configuration is deleted.

---

### User Story 3 - Tell a missing Buildx apart from a registry answer (Priority: P2)

A maintainer runs the script where Buildx isn't available. Today the script reports `inspection_inconclusive`,
exactly as for an unclear registry answer. After the fix, it reports a distinct reason that names Buildx as the
cause, still before any write and still with a failing exit status.

**Why this priority**: It removes guesswork, but the documentation fix alone unblocks the maintainer.

**Independent Test**: Run the script's automated tests with a stubbed Docker command that reports Buildx as missing;
the run fails with the distinct reason, makes no copy, and every existing fail-closed test still passes.

**Acceptance Scenarios**:

1. **Given** Buildx is unavailable, **When** the script previews or applies, **Then** it stops before any lookup or
   write with a reason that names Buildx and a non-zero exit status.
2. **Given** Buildx is available and the registry answer is unclear, **When** the script inspects a reference,
   **Then** it still reports `inspection_inconclusive` and stops without writing.

---

### User Story 4 - Rollback and other credential-free checks keep working (Priority: P2)

The rollback and the copy's final check ask for a Docker session with no registry credentials. A maintainer who
creates that session with a new, empty configuration also loses the active Docker context. After the fix, every
runbook step that uses a temporary or credential-free Docker configuration describes the same approach, and the
administrative-steps table in `docs/runbooks/terraform-delivery.md` stays consistent with the image publishing
runbook.

**Why this priority**: Rollback is rare but time-critical; it must not hit the same trap.

**Independent Test**: Read every runbook step that uses a temporary or credential-free Docker configuration; each
links to or repeats the same approach, and the Terraform delivery table matches the image publishing runbook.

**Acceptance Scenarios**:

1. **Given** the rollback runbook, **When** the maintainer prepares the credential-free session, **Then** the step
   keeps the active Docker context and holds no registry credentials.
2. **Given** `docs/runbooks/terraform-delivery.md`, **When** a reader compares its copy step with the image
   publishing runbook, **Then** both describe the same script, owner, prerequisites and invocation guidance.

---

### Edge Cases

- The mirror is configured, but the tools environment hasn't been prepared yet: the runbook names the preparation
  step first; the no-sync run must not silently install unlocked versions.
- The tools lock changes later: the documented invocation keeps following the lock, with no version repeated in the
  runbook that could drift from it.
- Docker isn't installed or isn't on the path at all: the script still fails closed without writing; the reason
  names the missing tool rather than the registry.
- The maintainer's normal Docker configuration already holds a GHCR sign-in: the temporary sign-in and its removal
  must not leave the maintainer unsure which sign-in remains; the runbook states the effect.
- Buildx is present but the registry answers with an unknown error: the existing `inspection_inconclusive` reason
  and fail-closed behavior stay unchanged.
- Windows (PowerShell) and Linux or macOS shells: the runbook gives commands for the shells the development setup
  documents.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The image publishing runbook MUST give a script invocation for the one-time copy (preview and
  `--apply`) that works on a workstation whose package index points at the documented mirror, using the locked,
  hash-checked tools environment prepared as in `docs/development-setup.md`, without rewriting a lock and without
  repeating dependency versions in the runbook.
- **FR-002**: The runbook MUST state when the plain locked invocation applies (CI or the public registry) and keep
  it for that case.
- **FR-003**: The runbook MUST describe a short-lived Docker sign-in for the copy that keeps the Docker CLI plugins
  (Buildx) and the active Docker context available, keeps the registry credential out of the repository and off
  persistent plain-text storage, and ends with signing out and deleting the temporary configuration.
- **FR-004**: The runbook MUST add a check that Buildx is available in the temporary configuration before the
  preview, and say what to do when it fails.
- **FR-005**: When Buildx is unavailable, the copy script MUST stop before any registry lookup or write with a
  distinct reason that names Buildx, and a non-zero exit status. An unclear registry answer MUST still produce
  `inspection_inconclusive`; no existing fail-closed behavior may be weakened, and no Docker or registry error text
  may be exposed.
- **FR-006**: Every runbook step that uses a temporary or credential-free Docker configuration (the copy's final
  anonymous pull and the rollback's credential-free pull) MUST use the same approach for keeping the active Docker
  context, without registry credentials.
- **FR-007**: `docs/runbooks/terraform-delivery.md` and the copy script's own usage text MUST be consistent with
  the updated runbook.
- **FR-008**: Automated tests MUST cover the distinct Buildx-unavailable reason (no copy attempted, failing exit
  status) and keep every existing copy-script test passing.

### Key Entities

- **Tools environment**: the locked Python environment of `code/tools` that runs the copy script.
- **Temporary Docker configuration**: a short-lived Docker client configuration used only for the copy or a
  credential-free check, with access to the CLI plugins and the active context.
- **Failure reason**: the machine-readable `reason` that the copy script prints when it stops.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On a mirror workstation, 100% of the runbook's copy commands (preparation, Buildx check, preview,
  apply, clean-up) run as written, with no improvised command.
- **SC-002**: 0 dependency versions are hard-coded in the runbook's script invocations.
- **SC-003**: A run without Buildx reports a reason that names Buildx in 100% of the automated test cases, with 0
  copy attempts.
- **SC-004**: Every existing copy-script test passes unchanged in intent (0 fail-closed behaviors removed).
- **SC-005**: Every runbook step that uses a temporary or credential-free Docker configuration (at least the copy
  sign-in, the copy's final pull and the rollback pull) describes the same approach.

## Assumptions

- The copy itself is complete and verified (issue #113); this feature fixes documentation for future copies,
  reruns and rollbacks, plus the optional failure reason.
- The documented mirror path is the one in `docs/development-setup.md` (the ignored `code/.local/feeds.toml`
  file loaded by `ci.py prepare`); maintainers have Docker Desktop or Docker Engine with the Buildx plugin.
- No workflow, image, package, tag or Terraform configuration changes.
