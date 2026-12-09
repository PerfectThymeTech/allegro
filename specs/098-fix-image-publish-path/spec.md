# Feature Specification: Publish images under the PerfectThymeTech organization

**Feature Branch**: `copilot/fix-publish-images-permission-issue`

**Created**: 2026-12-08

**Issue**: #98

**Status**: Clarified

**Input**: User description: "Issue #98: [Bug]: Publish Images fails after the move to PerfectThymeTech (ghcr.io/marvinbuss/caller-ai not writable). Publish Images fails on `main` since the repository moved from the `marvinbuss` account to the `PerfectThymeTech` organization. Neither image is published. The jobs Publish runtime and Publish management fail in the step Publish the immutable tags with `denied: permission_denied: The requested installation does not exist.` when they push to `ghcr.io/marvinbuss/caller-ai/<image>`, a package path owned by the `marvinbuss` user account that this repository's workflow credentials can no longer write to. Expected: Publish Images publishes both images, with their immutable tags, to a container registry path owned by the `PerfectThymeTech` organization; everything that names the image path (the publishing workflow, the published-image checks and their tests, the int environment, the Terraform tests and the module example, and the docs) uses the new path; the images stay public and their tags stay immutable. Out of scope: other references to `marvinbuss/caller-ai` as the repository name (identity federation script, Terraform delivery tests) and the Azure sign-in of the Terraform workflows."

**Restores**: FR-009 of `specs/008-allegro-platform-hardening` ("Everything that depends on the repository name MUST keep working after the rename: automated checks, image publication, deployments to int") and FR-036 of `specs/004-int-environment-setup` (CI publishes both application images as public images with immutable tags). This feature supersedes the image-path part of FR-011 of `specs/008-allegro-platform-hardening` ("Container image paths (`ghcr.io/marvinbuss/caller-ai/...`) ... MUST NOT change"), which assumed the repository stayed under the same owner.

## Clarifications

### Session 2026-12-09

- Q: Which container registry path, owned by the PerfectThymeTech organization, should the runtime and management images be published to? → A: `ghcr.io/perfectthymetech/allegro/runtime` and `ghcr.io/perfectthymetech/allegro/management` (FR-001).
- Q: How should the int environment file point to images under the new path, given that the tag it pins today exists only under the old path? → A: Switch int to the new path and keep the pinned tag. After the first successful publication under the new path, a maintainer copies the pinned tag of each image from the old path to the new one once, keeping its digest; the runbook documents the copy and its check (FR-005, FR-010).
- Q: How should SC-003 (zero occurrences of the old path) be reconciled with FR-004 and FR-010, which need the old path in the rejection test and as the copy source? → A: SC-003 allows exactly those two exceptions: the old-path source in the one-time copy instructions of `docs/runbooks/image-publishing.md` and the verifier tests that reject the old path (analyze I1).
- Q: How can the copy avoid overwriting a tag when a concurrent writer could act between its final lookup and creation? → A: The maintainer must have exclusive control of both pinned destination tags throughout the copy, stop other publishers and stop the copy if exclusivity cannot be ensured; retain the final recheck (analyze pass 4, Q3).
- Q: How does the no-overwrite guarantee account for overlapping publishing runs? → A: It requires that publishers do not overlap for the same tag; this existing limitation is tracked in #102 (analyze pass 5, Q1).
- Q: What happens if a copy lookup or conflict occurs after the first image was copied? → A: Preflight conflicts or inconclusive lookups cause no writes; after copying begins, stop without further writes and allow a safe retry (analyze pass 5, Q2).

## Background

Before the move, the last successful publication was run 47937483827 (commit `0231123`, 2026-12-07). Since the move, every push to `main` fails publication (first failure: run 48076934733, commit `2868661`). Build and scan still pass; only the push to the registry is denied, because the registry path belongs to the former owner account, not to the organization that now owns the repository.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Images publish again after a merge to main (Priority: P1)

A maintainer merges a change to `main` (or starts **Publish Images** by hand). Both application images, runtime and management, are built, scanned and published with their immutable tags to a registry path owned by the `PerfectThymeTech` organization, and anyone can pull them without credentials.

**Why this priority**: Without published images no new version can reach the int environment. This is the defect itself.

**Independent Test**: After both new packages are public, run **Publish Images** on a new `main` commit and check that both jobs succeed, that the summaries report both digests under the new path, and that both anonymous checks succeed.

**Acceptance Scenarios**:

1. **Given** both packages are public and a new commit on `main`, **When** **Publish Images** runs, **Then** both jobs succeed, publish `sha-<commit>` under the new path, pass anonymous checks and report both digests.
2. **Given** a release tag `v<major>.<minor>.<patch>` on a commit not yet published under the new path, **When** **Publish Images** runs for it, **Then** both images are also published with that version tag under the new path.
3. **Given** a tag that already exists under the new path, **When** **Publish Images** runs again for the same commit, **Then** the run fails before pushing and the existing tag is left unchanged.
4. **Given** a newly published image, **When** someone without credentials pulls it, **Then** the pull succeeds.

---

### User Story 2 - int keeps deploying from published images (Priority: P2)

An operator deploys the int environment. The environment file names images under the new path, at tags that exist there, so the app environment deployment and its image check succeed.

**Why this priority**: The int environment must keep working after the move (FR-009 of feature 008), but it is deployed by hand and only after images exist under the new path.

**Independent Test**: Check that every image the int environment file names is under the new path and that each named tag can be pulled anonymously from it.

**Acceptance Scenarios**:

1. **Given** the int environment file after this change, **When** its image references are read, **Then** the runtime and management references both use the new path.
2. **Given** those references and the completed one-time copy (FR-010), **When** each named tag is pulled without credentials from the new path, **Then** the pull succeeds with the same digest as under the old path.

---

### User Story 3 - Docs and examples point to the new path (Priority: P3)

A contributor reads the container, image publishing or Terraform delivery documentation, or a Terraform module example, and sees the new image path, so nobody copies the old, unwritable path.

**Why this priority**: Prevents the defect from being reintroduced and keeps the documentation accurate (constitution Principle III), but does not block publication.

**Independent Test**: Search the maintained docs, the workflow, the published-image checks and tests, the int environment and the Terraform tests and examples for the old image path; only the SC-003 exceptions remain.

**Acceptance Scenarios**:

1. **Given** the maintained docs, the publishing workflow, the published-image checks and their tests, the int environment and the Terraform tests and module example, **When** they are searched for `ghcr.io/marvinbuss/caller-ai`, **Then** matches occur only in the runbook copy source and verifier tests rejecting the old path (SC-003).

---

### Edge Cases

- The new packages do not exist yet. The first publication creates them private, pushes the bootstrap SHA tags and fails the anonymous checks. A maintainer makes both packages public, then publishes a new `main` commit; rerunning the bootstrap SHA fails with `published_image_tag_exists` and must not overwrite those tags.
- The published-image checks receive an image under the old path or any other path. They reject it as an invalid reference instead of querying the registry.
- The registry path must be lowercase: the organization name `PerfectThymeTech` appears in lowercase in the path.
- int is deployed before the one-time copy of its pinned tag (FR-010). Do not rely on the automated image check to detect a wrong repository or stale serving revision. Before deploying, pull both exact references anonymously and compare their expected digests; afterwards inspect and record each serving revision's full image reference.
- Images already published under the old path stay where they are: nothing is deleted or overwritten under either path.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: **Publish Images** MUST publish the runtime and management images to `ghcr.io/perfectthymetech/allegro/runtime` and `ghcr.io/perfectthymetech/allegro/management` (the **new path**), a path owned by the `PerfectThymeTech` organization that the workflow's own repository credentials can write to, without any personal or long-lived credential.
- **FR-002**: With no overlapping publishers for the same tag, published tags MUST stay immutable under the new path: an existing tag MUST NOT be overwritten, and the run MUST fail before pushing when a tag already exists. Operators MUST prevent such overlap; the existing workflow limitation is tracked in #102.
- **FR-003**: Images published under the new path MUST be pullable without credentials, and the workflow MUST keep proving that and reporting each digest.
- **FR-004**: The published-image checks MUST accept only the new path for the runtime and management images and MUST reject the old path as an invalid reference.
- **FR-005**: The int environment file MUST name the runtime and management images under the new path and MUST keep the tag it pins today (`sha-3d585e3ad303d7553d425da22de721312fb3670e`), so int keeps running the same build.
- **FR-006**: The Terraform tests of the app environment and the container app module, and the image repository example of the container app module, MUST use the new path.
- **FR-007**: The container, image publishing and Terraform delivery documentation MUST name the new path, explain why it moved, and document the private-package bootstrap, making both packages public, and publishing a new main commit.
- **FR-008**: Images already published under the old path MUST NOT be deleted or modified by this change.
- **FR-009**: Other references to `marvinbuss/caller-ai` or `marvinbuss/allegro` as the repository name (identity federation script and its tests, Terraform delivery tests, the Azure sign-in of the Terraform workflows) MUST NOT change in this feature.
- **FR-010**: After the first successful publication under the new path, a maintainer MUST use a version-controlled, tested administrator script to copy each int-pinned tag from the old path with its digest unchanged. The maintainer MUST ensure exclusive control of both pinned destination tags throughout the copy, stopping other publishers and not proceeding if exclusivity cannot be ensured. The script MUST preview without changes by default, preflight both images before writing, recheck each destination immediately before creation, and skip matching tags. Preflight conflicts or inconclusive lookups MUST stop without writes; failures after copying begins MUST stop without further writes and support a safe retry without overwriting tags. It MUST verify both destination digests and anonymous pulls, print the identifiers, use only the maintainer's short-lived sign-in, and document rights, inputs, failures and recovery. Until verification succeeds, int MUST NOT be deployed.

### Key Entities

- **Published image**: an application image (runtime or management) in the container registry, identified by its path and an immutable tag (`sha-<commit>` or `v<major>.<minor>.<patch>`), with a digest. It is public.
- **Image path**: the registry location of an application image. It decides who may publish (the owner of the path) and is named by the workflow, the checks, the int environment, the Terraform tests and the docs.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The first **Publish Images** run on `main` after both packages are public succeeds for both images (2 of 2 jobs), passes both anonymous checks and reports both digests.
- **SC-002**: After the one-time copy (FR-010), 100% of the image references in the int environment file can be pulled without credentials, with the same digests as under the old path.
- **SC-003**: Zero occurrences of the old image path remain in the maintained docs, the publishing workflow, the published-image checks and their tests, the int environment and the Terraform tests and examples, except the old-path source in the one-time copy instructions of `docs/runbooks/image-publishing.md` (FR-010) and the verifier tests that reject the old path (FR-004). The administrator script and its tests may also identify the copy source (FR-010).
- **SC-004**: All existing automated checks (project checks and Terraform tests) pass with the new path.

## Assumptions

- The repository stays in the `PerfectThymeTech` organization, keeps its repository ID (`1430241032`), and the organization lets repository workflows create and write packages with the workflow's own credentials.
- A maintainer with organization package permissions makes the new packages public after their first publication, as the image publishing runbook describes.
- Images under the old path remain available as history; cleaning them up, if ever wanted, is a separate decision.
- The Azure sign-in, the identity federation script and other repository-name references are tracked separately (out of scope, FR-009).
- Publishing a release for an already-published commit and overlapping `main`/release runs are existing workflow limitations, out of scope and tracked in #102.
