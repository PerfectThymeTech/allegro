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
has to improvise an unpinned command. After the fix, the runbook tells mirror workstations to prepare the tools
environment with the existing hash-checked preparation of the development setup and then run the script in that
environment without syncing it. It keeps the plain locked invocation and says it is the right one in CI and with
the public registry.

**Why this priority**: Without a working command, the copy (and any future rerun or recovery) depends on
undocumented workarounds that bypass the lock.

**Independent Test**: On a workstation with the mirror configured, prepare the tools environment as documented and
run the documented preview command; it starts the script (and reaches its first registry lookup) instead of failing
on the lock. Without a mirror, the plain locked command still works.

**Acceptance Scenarios**:

1. **Given** a workstation whose package index points at the documented mirror, **When** the maintainer runs the
   runbook's hash-checked preparation and then the preview command without syncing, as written, **Then** the script
   runs with the dependency versions of the tools lock, without rewriting any lock file.
2. **Given** a workstation or CI runner that uses the public registry, **When** the maintainer runs the locked
   command, **Then** it works as before, and the runbook says that this is the case in which it applies.

---

### User Story 2 - Sign in briefly without hiding Buildx or the active Docker context (Priority: P1)

The runbook asks for a short-lived, ephemeral Docker sign-in. A maintainer who points Docker at a new, empty
configuration directory also hides the Docker CLI plugins (Buildx) and the active Docker context, so the script's
inspection fails and the preview or `--apply` stops with `inspection_inconclusive` and no hint of the cause. After
the fix, the runbook describes a short-lived sign-in that keeps Buildx and the active context available and keeps
the credential out of the repository and off ordinary plain-text disk: on Linux and WSL the temporary configuration
lives on memory-backed storage, and on Windows and macOS it uses the operating system's credential helper. The
runbook removes the sign-in and the temporary configuration afterwards, and warns that the shared credential helper
can also remove the usual `ghcr.io` sign-in. It also adds a quick check that Buildx is available before the
preview.

**Why this priority**: The copy (and any recovery rerun) fails closed at the first step otherwise; the maintainer
can't tell a missing tool from a registry answer.

**Independent Test**: Follow the runbook's sign-in steps on a workstation with Docker Desktop; the Buildx check
prints a version, the preview runs, and after sign-out the temporary configuration is gone and the registry
credential is no longer stored in memory or in the credential helper.

**Acceptance Scenarios**:

1. **Given** the runbook's temporary sign-in steps, **When** the maintainer runs the Buildx check, **Then** it
   succeeds in the temporary configuration before any preview.
2. **Given** the temporary configuration, **When** the maintainer runs the preview, **Then** the script reaches the
   registry with the active Docker context and the short-lived credential.
3. **Given** the copy is finished or abandoned, **When** the maintainer follows the clean-up step, **Then** the
   registry sign-in is removed and the temporary configuration is deleted.
4. **Given** a Windows or macOS workstation whose usual Docker configuration is signed in to `ghcr.io` through the
   same operating-system credential helper, **When** the maintainer reads the sign-in and clean-up steps, **Then**
   the runbook warns that the temporary sign-in and its sign-out can replace and remove that usual sign-in.

---

### User Story 3 - Tell a missing Buildx apart from a registry answer (Priority: P2)

A maintainer runs the script where Buildx isn't available. Today the script reports `inspection_inconclusive`,
exactly as for an unclear registry answer. After the fix, it first verifies that Buildx is runnable and otherwise
stops with `buildx_unavailable`, before any lookup or write and with exit status 2.

**Why this priority**: It removes guesswork, but the documentation fix alone unblocks the maintainer.

**Independent Test**: Run the script's automated tests with a stubbed Docker command that reports Buildx as missing;
the run fails with `buildx_unavailable` and exit status 2, makes no lookup or copy, and every existing fail-closed
test still passes.

**Acceptance Scenarios**:

1. **Given** Buildx is unavailable, **When** the script previews or applies, **Then** it stops before any lookup or
   write with the reason `buildx_unavailable` and exit status 2.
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
  step first; running without syncing must not silently install unlocked versions.
- The tools lock changes later: the documented invocation keeps following the lock, with no version repeated in the
  runbook that could drift from it.
- Docker isn't installed or isn't on the path at all: Buildx isn't runnable either, so the script stops with
  `buildx_unavailable` before any lookup and without writing.
- The maintainer's normal Docker configuration already holds a GHCR sign-in through the operating system's credential
  helper (Windows or macOS): the runbook warns that the temporary sign-in can replace it and signing out can remove
  it, so the maintainer knows to sign in again afterwards.
- Linux or WSL without memory-backed storage for the temporary configuration: the runbook says to stop rather than
  write the credential to ordinary disk.
- Docker picks a credential helper by itself for a configuration that holds no sign-in (Credential Manager on
  Windows, Keychain on macOS, and `pass` or Secret Service on Linux when installed): on Linux and WSL the credential
  must still stay in the memory-backed configuration, and a credential-free session on any platform must not send a
  `ghcr.io` sign-in stored in that helper.
- Buildx is present but the registry answers with an unknown error: the existing `inspection_inconclusive` reason
  and fail-closed behavior stay unchanged.
- Windows (PowerShell) and Linux, WSL or macOS shells: the runbook gives commands for each platform's sign-in and
  clean-up, matching the shells the development setup documents.

## Clarifications

### Session 2026-12-14

- Q: Where may the maintainer's short-lived GHCR credential be stored while the temporary Docker configuration is in use? → A: Per platform: on Linux and WSL the temporary configuration lives on memory-backed storage, so the credential stays in memory; on Windows and macOS the temporary configuration uses the operating system's credential helper. Credentials stay off ordinary plain-text disk. The runbook documents signing out and deleting the temporary directory, and warns explicitly that signing out through the shared helper can also remove the usual `ghcr.io` sign-in (FR-003).
- Q: Should this fix also change the copy script so that a missing Buildx produces its own failure reason instead of `inspection_inconclusive`? → A: Yes. Before any lookup, the script verifies that Buildx is runnable; otherwise it stops with `buildx_unavailable`, exit status 2 and no writes. Registry inspection problems keep `inspection_inconclusive` (FR-005).
- Q: Which script invocation should the runbook give for a workstation that uses the package mirror? → A: The existing hash-checked `ci.py prepare` path of `docs/development-setup.md`, then running the script in the prepared tools environment with `--no-sync`; `--locked` stays for CI and the public registry (FR-001, FR-002).
- Q: How is SC-001 ("on a mirror workstation, the runbook's copy commands run as written") verified for this fix? → A: Before merge, the maintainer follows the updated runbook's read-only steps once on a mirror workstation: tools preparation, temporary sign-in, Buildx check, preview without `--apply`, sign-out and clean-up, then the credential-free pull of both int references. The maintainer confirms the result in a PR comment. This is a verification still to come, not a claim that it passed. `--apply` isn't rerun: the automated tests cover the write path. The remaining checks run in the agent's sandbox (SC-001).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: For a workstation whose package index points at the documented mirror, the image publishing
  runbook MUST tell the maintainer to prepare the tools environment with the existing hash-checked preparation of
  `docs/development-setup.md` (`ci.py prepare`) and then run the copy script (preview and `--apply`) in that
  prepared environment without syncing it. The runbook MUST NOT rewrite a lock, install unlocked versions, or repeat
  dependency versions.
- **FR-002**: The runbook MUST keep the plain locked invocation (`--locked`) and state that it applies in CI and with
  the public registry.
- **FR-003**: The runbook MUST describe a short-lived Docker sign-in for the copy that keeps the Docker CLI plugins
  (Buildx) and the active Docker context available and keeps the registry credential out of the repository and off
  ordinary plain-text disk: on Linux and WSL, the temporary configuration MUST live on memory-backed storage so the
  credential stays in memory; on Windows and macOS, the temporary configuration MUST use the operating system's
  credential helper. The steps MUST end with signing out of the registry and deleting the temporary configuration
  directory, and MUST warn explicitly that signing in and out through the shared credential helper can replace and
  remove the maintainer's usual `ghcr.io` sign-in. The runbook MUST give these commands for each platform.
- **FR-004**: The runbook MUST add a check that Buildx is available in the temporary configuration before the
  preview, and say what to do when it fails.
- **FR-005**: Before any registry lookup, in preview and with `--apply`, the copy script MUST verify that Buildx is
  runnable. If it isn't (including when Docker itself is missing), the script MUST stop with the reason
  `buildx_unavailable`, exit status 2 and no writes. Registry inspection problems MUST still produce
  `inspection_inconclusive`; no existing fail-closed behavior may be weakened, and no Docker or registry error text
  may be exposed.
- **FR-006**: Every runbook step that uses a temporary or credential-free Docker configuration (the copy's final
  anonymous pull and the rollback's credential-free pull) MUST use the same approach for keeping the active Docker
  context, without registry credentials.
- **FR-007**: `docs/runbooks/terraform-delivery.md` and the copy script's own usage text MUST be consistent with
  the updated runbook.
- **FR-008**: Automated tests MUST cover the `buildx_unavailable` reason (Buildx check fails or Docker is missing:
  no lookup, no copy, exit status 2) and keep every existing copy-script test passing.

### Key Entities

- **Tools environment**: the locked Python environment of `code/tools` that runs the copy script.
- **Temporary Docker configuration**: a short-lived Docker client configuration used only for the copy or a
  credential-free check, with access to the CLI plugins and the active context.
- **Failure reason**: the machine-readable `reason` that the copy script prints when it stops, such as
  `buildx_unavailable` (Buildx isn't runnable) or `inspection_inconclusive` (an unclear registry answer).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Before merge, the maintainer follows the updated runbook's read-only steps once on a mirror
  workstation, as written and with no improvised command: tools preparation, temporary sign-in, Buildx check,
  preview without `--apply`, sign-out and clean-up, then the credential-free pull of both int references from
  `int.tfvars.json`. 100% of these steps succeed, and the maintainer confirms the result in a PR comment. Until that
  comment exists, SC-001 is unverified and isn't reported as met. `--apply` isn't rerun for this check: its write
  path is covered by the automated tests (SC-003, SC-004).
- **SC-002**: 0 dependency versions are hard-coded in the runbook's script invocations.
- **SC-003**: A run without Buildx reports `buildx_unavailable` with exit status 2 in 100% of the automated test
  cases, with 0 registry lookups and 0 copy attempts.
- **SC-004**: Every existing copy-script test passes unchanged in intent (0 fail-closed behaviors removed).
- **SC-005**: Every runbook step that uses a temporary or credential-free Docker configuration (at least the copy
  sign-in, the copy's final pull and the rollback pull) describes the same approach.

## Assumptions

- The copy itself is complete and verified (issue #113); this feature fixes documentation for future copies,
  reruns and rollbacks, plus the script's `buildx_unavailable` reason (clarify session 2026-12-14).
- The documented mirror path is the one in `docs/development-setup.md` (the ignored `code/.local/feeds.toml`
  file loaded by `ci.py prepare`); maintainers have Docker Desktop or Docker Engine with the Buildx plugin.
- No workflow, image, package, tag or Terraform configuration changes.
- The SC-001 verification needs only the maintainer's read access to the int references, not write rights to
  either package, and changes no image or tag.
- The fix changes the text and commands of the existing runbooks and the script, and adds or changes no diagram:
  the image publishing runbook has none, and the Terraform delivery diagram shows the workflow run, not the copy.
