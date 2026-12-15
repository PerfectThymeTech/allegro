# Feature Specification: Publish Images adds release tags to published commits and never double-writes a tag

**Feature Branch**: `copilot/fix-publish-images-release-tag`

**Created**: 2026-12-15

**Issue**: #102

**Status**: Draft

**Restores**: FR-036 of `specs/004-int-environment-setup` (published versions MUST NOT be overwritten) and FR-002 of `specs/098-fix-image-publish-path` (published tags stay immutable), which today hold only while operators prevent overlapping publishers. It also makes the release path of User Story 1, scenario 2 of `specs/098-fix-image-publish-path` work for the normal case, a release of a commit that `main` already published.

**Input**: User description: "Issue #102: [Bug]: Publish Images can't add a release tag to a published commit, and overlapping runs can write the same tag. (1) For a `v*` tag, the workflow checks that both `sha-<commit>` and `v<major>.<minor>.<patch>` are free before any push. When the release commit was already published from `main` (the normal case), `sha-<commit>` exists, so both jobs fail and the version tag is never published. (2) The concurrency group is per Git ref, so a `main` run and a `v*` run for the same commit run in parallel; both can find `sha-<commit>` free before either pushes it, and then both write it. Expected: a release of a commit that `main` already published adds only the version tag, pointing at the same digest as `sha-<commit>`, and never rewrites `sha-<commit>`; a duplicate version tag still fails before any push; a policy for a release of a commit that `main` never published; two publications of the same commit never both write the same tag; regression tests for both cases, for the runtime and management images."

## Background

**Publish Images** runs on a push to `main`, on a `v*` Git tag and by hand. Each run publishes two application images, runtime and management. A `main` run publishes `sha-<commit>`; a release run adds `v<major>.<minor>.<patch>`. Tags are immutable: a run checks that its tags are free before it builds and fails when one exists.

Two gaps exist on `main` today:

1. A release run checks `sha-<commit>` too. When `main` already published the commit, the check fails, so the release can never be published for that commit.
2. Runs are grouped per Git ref, so a `main` run and a release run for the same commit can overlap. The free-tag check and the push are separate steps, and the registry has no write that refuses to replace a tag, so both runs can find `sha-<commit>` free and both write it. The image publishing runbook currently asks operators to prevent this overlap by hand.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Release a commit that main already published (Priority: P1)

A maintainer pushes a release tag `vX.Y.Z` on a commit that **Publish Images** already published from `main`. Both images gain the version tag, which points at exactly the image that `sha-<commit>` already names. Nothing is rebuilt under `sha-<commit>`, and `sha-<commit>` is never rewritten.

**Why this priority**: This is the normal release flow and today it always fails, so no version tag can be published.

**Independent Test**: For each image, simulate a registry where `sha-<commit>` exists and `vX.Y.Z` does not, run the release publication, and check that only `vX.Y.Z` is written, with the digest of `sha-<commit>`.

**Acceptance Scenarios**:

1. **Given** `sha-<commit>` exists for both images and `vX.Y.Z` does not, **When** **Publish Images** runs for the release tag, **Then** both jobs succeed, each publishes only `vX.Y.Z` with the same digest as its `sha-<commit>`, prove `vX.Y.Z` can be pulled without credentials, and report the digest.
2. **Given** `vX.Y.Z` already exists for an image, **When** **Publish Images** runs for the release tag, **Then** that job fails before any push and both existing tags are left unchanged.
3. **Given** a release run, **When** it publishes, **Then** it never writes `sha-<commit>` when that tag already exists.

---

### User Story 2 - Release a commit that main has not published (Priority: P2)

A maintainer pushes a release tag on a commit for which `sha-<commit>` does not exist yet (for example, the tag was pushed before the `main` run finished, or the commit never reached `main`). The run follows one documented policy [NEEDS CLARIFICATION: Should a release of a commit that `main` never published fail with a clear reason, or build, scan and publish both `sha-<commit>` and the version tag?].

**Why this priority**: Less common than User Story 1, but without a defined outcome the run either fails confusingly or publishes an unreviewed build.

**Independent Test**: For each image, simulate a registry where neither tag exists, run the release publication, and check the chosen policy's outcome.

**Acceptance Scenarios**:

1. **Given** neither `sha-<commit>` nor `vX.Y.Z` exists, **When** **Publish Images** runs for the release tag, **Then** the run follows the chosen policy and reports the outcome in the job summary, and no existing tag is overwritten.

---

### User Story 3 - Overlapping publications never write the same tag twice (Priority: P1)

A maintainer pushes a release tag while the `main` run for the same commit is still running, or starts a manual run while another run for the same commit is in progress. At most one run writes any given tag; the other either waits and then sees the tag as already published, or fails before pushing.

**Why this priority**: Tag immutability is a published guarantee (FR-036 of feature 004); today it depends on operators preventing overlap by hand.

**Independent Test**: Check that the workflow's run grouping places every run for the same publication target in one group that never runs two members at once and never cancels a running publication, for both images.

**Acceptance Scenarios**:

1. **Given** a `main` run for a commit is in progress, **When** a release run for the same commit starts, **Then** it does not check or write any tag until the `main` run has finished, and then follows User Story 1 or User Story 2.
2. **Given** two runs for the same commit, **When** both have finished, **Then** each tag of each image was written at most once.
3. **Given** runs for different commits, **When** they start together, **Then** they are not delayed by each other.

---

### Edge Cases

- A rerun of a successful `main` run for the same commit still fails before any push, because `sha-<commit>` exists (FR-002 of feature 098 is unchanged for `main` runs).
- A rerun of a successful release run fails before any push, because the version tag exists.
- Two release tags on the same commit (for example `v1.0.0` and `v1.0.1`) each add only their own version tag, both pointing at the `sha-<commit>` digest.
- `sha-<commit>` exists for one image but not the other (for example a `main` run where one job failed). Each image job decides on its own, from its own tags.
- The registry lookup of `sha-<commit>` or the version tag is inconclusive (network or permission error). The run fails before any push, as it does today.
- A Git tag that does not match `v<major>.<minor>.<patch>` (for example `v1.2` or `v1.2.3-rc1`) publishes no version tag; this is today's behaviour and does not change.
- While a run waits for another run of the same commit, a third run for that commit is queued. The publication rules must not silently drop a release publication; if the run grouping can cancel a waiting run, the runbook says how to rerun it.
- The existing image named by `sha-<commit>` was published some time ago, and new vulnerabilities may have been found since. [NEEDS CLARIFICATION: Should a release that adds a version tag to an already published image scan that image again and fail on HIGH or CRITICAL findings before adding the tag?]

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: For a release tag `v<major>.<minor>.<patch>` on a commit whose `sha-<commit>` image already exists, **Publish Images** MUST publish only the version tag for each image, pointing at the same digest as that image's `sha-<commit>`, and MUST NOT rebuild, push or otherwise rewrite `sha-<commit>`.
- **FR-002**: A release run MUST fail before any push when the version tag already exists for that image, leaving both existing tags unchanged.
- **FR-003**: For a release tag on a commit whose `sha-<commit>` image does not exist, **Publish Images** MUST follow one documented policy [NEEDS CLARIFICATION: fail with a clear reason, or build, scan and publish both tags?], and MUST NOT overwrite any existing tag.
- **FR-004**: Two **Publish Images** runs that can write the same tag of the same image MUST NOT both write it: runs for the same commit MUST NOT check or push tags at the same time, and a running publication MUST NOT be cancelled by a later run.
- **FR-005**: Runs for `main` commits MUST keep today's behaviour: check that `sha-<commit>` is free before building, build, scan for secrets and HIGH or CRITICAL vulnerabilities, publish, prove anonymous pull and report the digest. An existing `sha-<commit>` still fails the run before any push.
- **FR-006**: Every published tag MUST be proven pullable without credentials and its digest MUST be reported in the job summary, for both the release-only path and the full build path.
- **FR-007**: The runtime and management images MUST follow the same rules, and each image job MUST decide from its own image's tags.
- **FR-008**: Automated regression tests MUST cover, for both images: a release of an already published commit (only the version tag is written, with the existing digest), a duplicate version tag (fails before any push), a release of an unpublished commit (the FR-003 policy), and the overlap protection of FR-004.
- **FR-009**: The image publishing runbook MUST describe the release flow, the FR-003 policy and how overlapping runs are coordinated, and MUST drop the instruction that operators prevent overlapping publishers by hand.
- **FR-010**: The workflow MUST NOT gain any step that deletes or prunes package versions, and MUST keep its permissions (`contents: read`, plus `packages: write` for the publishing jobs only).

### Key Entities

- **Published image**: an application image (runtime or management) in the container registry, identified by its path and an immutable tag, with a digest. Public.
- **Commit tag** (`sha-<40 hex>`): the tag a `main` publication writes for the commit it built. Written at most once.
- **Version tag** (`v<major>.<minor>.<patch>`): the tag a release publication writes. Written at most once and names the same digest as the commit tag of the release commit.
- **Publication run**: one **Publish Images** run for one Git ref (`main`, a release tag, or a manual start) and one commit; it has one job per image.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A release of a commit that `main` already published succeeds for 2 of 2 images, and for each image the version tag and `sha-<commit>` report the same digest.
- **SC-002**: In 100% of regression test cases, for both images, no existing tag is written a second time, and a duplicate version tag fails before any push.
- **SC-003**: Two runs for the same commit started within the same minute never run their tag check and push steps at the same time, and each tag of each image is written at most once.
- **SC-004**: `main` publications behave as before: the existing published-image tests and project checks pass unchanged, apart from tests that assert the old release tag selection or run grouping.

## Assumptions

- Release tags are normally cut on commits that `main` already published, so User Story 1 is the main path.
- The registry (GitHub Container Registry) offers no write that refuses to replace an existing tag, so preventing double writes relies on not running publications of the same commit at the same time, plus the existing free-tag check (see the one-time copy section of `docs/runbooks/image-publishing.md`).
- Adding a version tag to an existing image does not need the image's build inputs again; it reuses the registry content of `sha-<commit>`.
- The published-image checks keep accepting only the organization path and the `sha-<40 hex>` and `v<major>.<minor>.<patch>` tag forms (feature 098).
- Deleting or moving a published tag stays a manual maintainer decision outside this workflow.
