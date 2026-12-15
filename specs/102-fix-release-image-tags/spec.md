# Feature Specification: Publish Images adds release tags to published commits and never double-writes a tag

**Feature Branch**: `copilot/fix-publish-images-release-tag`

**Created**: 2026-12-15

**Issue**: #102

**Status**: Clarifying

**Restores**: FR-036 of `specs/004-int-environment-setup` (published versions MUST NOT be overwritten) and FR-002 of `specs/098-fix-image-publish-path` (published tags stay immutable), which today hold only while operators prevent overlapping publishers. It also makes the release path of User Story 1, scenario 2 of `specs/098-fix-image-publish-path` work for the normal case, a release of a commit that `main` already published.

**Input**: User description: "Issue #102: [Bug]: Publish Images can't add a release tag to a published commit, and overlapping runs can write the same tag. (1) For a `v*` tag, the workflow checks that both `sha-<commit>` and `v<major>.<minor>.<patch>` are free before any push. When the release commit was already published from `main` (the normal case), `sha-<commit>` exists, so both jobs fail and the version tag is never published. (2) The concurrency group is per Git ref, so a `main` run and a `v*` run for the same commit run in parallel; both can find `sha-<commit>` free before either pushes it, and then both write it. Expected: a release of a commit that `main` already published adds only the version tag, pointing at the same digest as `sha-<commit>`, and never rewrites `sha-<commit>`; a duplicate version tag still fails before any push; a policy for a release of a commit that `main` never published; two publications of the same commit never both write the same tag; regression tests for both cases, for the runtime and management images."

## Clarifications

### Session 2026-12-15

- Q: When a release tag `vX.Y.Z` is pushed on a commit for which `sha-<commit>` does not exist yet, what should **Publish Images** do? → A: Option A. If the commit image is still missing once the run's turn comes (after any earlier run for the same commit has finished), fail before any push with a clear reason in the job summary. The maintainer lets `main` publish the commit, then reruns the release. The release path never builds (FR-003, User Story 2; @marvinbuss, PR #196 comment 7733573768).
- Q: Before a release adds `vX.Y.Z` to an image that `sha-<commit>` already names, should the run scan that published image again and fail on findings? → A: Option A. Rescan the exact published image by its digest, with the same pinned scanner and policy as a `main` run, and block the version tag on any secret or HIGH or CRITICAL finding. The version tag and the commit tag must identify the same digest (FR-011, FR-001; @marvinbuss, PR #196 comment 7733573768).
- Q: How should **Publish Images** keep two runs from writing the same tag at the same time? → A: Option A. Serialize `main`, release and manual publications by commit; publications of different commits may run in parallel. Never cancel a running publication, and document how to rerun a waiting release run that another pending run displaced (FR-004, FR-009, User Story 3; @marvinbuss, PR #196 comment 7733573768).
- Q: When a release run finds that one image is ready for `vX.Y.Z` but the other is not, should the ready image still get the version tag? → A: Option A. Preflight the runtime and management pair before pushing either version tag: both commit images must exist, both version tags must be free and both rescans must be clean. Otherwise the release fails before any push and names the blocking image. A registry failure between the two pushes is reported as a partial publication, distinct from a preflight failure, and the runbook documents a recovery that never overwrites an existing tag (FR-012, FR-013, FR-007, User Stories 1 and 2; @marvinbuss, PR #196 comment 7737158882).
- Q: If a release Git tag `vX.Y.Z` is moved to a different commit while the first run for it is still in progress, should the second run wait for the first one? → A: Option A. In addition to the per-commit rule, release runs for the same version tag run one at a time, even on different commits; if an earlier run published the version tag, the later one fails before any push. Unrelated commits and versions stay parallel, and a running publication is never cancelled (FR-004, User Story 3; @marvinbuss, PR #196 comment 7737158882).

## Background

**Publish Images** runs on a push to `main`, on a `v*` Git tag and by hand. Each run publishes two application images, runtime and management. A `main` run publishes `sha-<commit>`; a release run adds `v<major>.<minor>.<patch>`. Tags are immutable: a run checks that its tags are free before it builds and fails when one exists.

Two gaps exist on `main` today:

1. A release run checks `sha-<commit>` too. When `main` already published the commit, the check fails, so the release can never be published for that commit.
2. Runs are grouped per Git ref, so a `main` run and a release run for the same commit can overlap. The free-tag check and the push are separate steps, and the registry has no write that refuses to replace a tag, so both runs can find `sha-<commit>` free and both write it. The image publishing runbook currently asks operators to prevent this overlap by hand.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Release a commit that main already published (Priority: P1)

A maintainer pushes a release tag `vX.Y.Z` on a commit that **Publish Images** already published from `main`. Before writing anything, the run checks both images: each has its `sha-<commit>` image, neither has the version tag yet, and the rescan of each published image is clean. Only then do both images gain the version tag, which points at exactly the image that `sha-<commit>` already names. Nothing is built on the release path, and `sha-<commit>` is never rewritten.

**Why this priority**: This is the normal release flow and today it always fails, so no version tag can be published.

**Independent Test**: For each image, simulate a registry where `sha-<commit>` exists and `vX.Y.Z` does not, run the release publication, and check that the image named by `sha-<commit>` is scanned by its digest, that only `vX.Y.Z` is written, with that digest, and that it is written only after both images passed the preflight.

**Acceptance Scenarios**:

1. **Given** `sha-<commit>` exists for both images, `vX.Y.Z` does not, and the published images have no secret and no HIGH or CRITICAL finding, **When** **Publish Images** runs for the release tag, **Then** the release succeeds, and for each image it publishes only `vX.Y.Z` with the same digest as that image's `sha-<commit>`, proves `vX.Y.Z` can be pulled without credentials, and reports the digest.
2. **Given** `vX.Y.Z` already exists for either image, **When** **Publish Images** runs for the release tag, **Then** the release fails before any push for both images, its job summary names the image whose version tag exists, and every existing tag is left unchanged.
3. **Given** a release run, **When** it publishes, **Then** it never builds an image and never writes `sha-<commit>`.
4. **Given** the scan of either published image by its digest finds a secret or a HIGH or CRITICAL vulnerability, **When** **Publish Images** runs for the release tag, **Then** the release fails before adding `vX.Y.Z` to either image, its job summary names the blocking image and the finding, and `sha-<commit>` is left unchanged.
5. **Given** both images passed the preflight and `vX.Y.Z` was pushed for one image, **When** the registry fails before the other image's version tag is written, **Then** the run fails, its job summary reports a partial publication (distinct from a preflight failure) that names the image that has `vX.Y.Z` and the image that does not, and the runbook's recovery publishes the missing version tag at the digest the preflight checked without rewriting any existing tag.

---

### User Story 2 - Release a commit that main has not published (Priority: P2)

A maintainer pushes a release tag on a commit for which `sha-<commit>` does not exist yet, for one image or both, when the release run's turn comes, for example because the commit never reached `main` or its `main` publication failed. The release fails before any push for both images and its job summary names the image whose commit image is missing. The maintainer lets `main` publish the commit, then reruns the release run, which follows User Story 1.

**Why this priority**: Less common than User Story 1, but without a defined outcome the run either fails confusingly or publishes a build that `main` never published.

**Independent Test**: For each image, simulate a registry where that image's `sha-<commit>` is missing (alone, and together with the other image's), run the release publication, and check that it fails before any build or push for both images and names the missing commit image in the job summary.

**Acceptance Scenarios**:

1. **Given** `sha-<commit>` is missing for one or both images when the release run's turn comes, **When** **Publish Images** runs for the release tag, **Then** the release fails before any build or push for both images, its job summary names the image whose commit image is missing and says how to recover, and no tag is written.
2. **Given** that failed release run, **When** `main` has published the commit and the maintainer reruns the release run, **Then** it follows User Story 1.

---

### User Story 3 - Overlapping publications never write the same tag twice (Priority: P1)

A maintainer pushes a release tag while the `main` run for the same commit is still running, or starts a manual run while another run for the same commit is in progress. Runs for the same commit take turns: a later run waits until the earlier one has finished, then sees the tags the earlier run published. Release runs for the same version tag also take turns, even on different commits (for example when a release Git tag is deleted and pushed again on another commit). Runs that share neither the commit nor the version tag do not wait for each other.

**Why this priority**: Tag immutability is a published guarantee (FR-036 of feature 004); today it depends on operators preventing overlap by hand.

**Independent Test**: Check that the workflow's run grouping keeps every run for the same commit (from `main`, a release tag or a manual start), and every release run for the same version tag, from running its tag checks, scans and pushes at the same time as another, never cancels a running publication, lets runs that share neither the commit nor the version tag proceed independently, and that this holds for both images.

**Acceptance Scenarios**:

1. **Given** a `main` run for a commit is in progress, **When** a release run for the same commit starts, **Then** it does not check, scan or write any tag until the `main` run has finished, and then follows User Story 1 or User Story 2.
2. **Given** two runs for the same commit, **When** both have finished, **Then** each tag of each image was written at most once.
3. **Given** runs for different commits that do not publish the same version tag, **When** they start together, **Then** they are not delayed by each other.
4. **Given** a release run is waiting for its turn, **When** another run for the same commit or version tag is queued and the waiting release run is displaced without running, **Then** no tag was written by the displaced run and the runbook tells the maintainer how to rerun it.
5. **Given** a release run for `vX.Y.Z` on one commit is in progress, **When** a release run for `vX.Y.Z` on a different commit starts (the release Git tag was moved), **Then** it does not check, scan or write any tag until the first run has finished, and then fails before any push if the first run published `vX.Y.Z` for either image.

---

### Edge Cases

- A rerun of a successful `main` run for the same commit still fails before any push, because `sha-<commit>` exists (FR-002 of feature 098 is unchanged for `main` runs).
- A rerun of a successful release run fails before any push, because the version tag exists.
- Two release tags on the same commit (for example `v1.0.0` and `v1.0.1`) each rescan the published image and add only their own version tag, both pointing at the `sha-<commit>` digest.
- `sha-<commit>` exists for one image but not the other (for example a `main` run where one job failed). A `main` run still decides per image, from its own tags. A release of that commit fails before any push for both images and names the image without a commit image; once `main` has published that image, the release run can be rerun.
- A release Git tag is deleted and pushed again on another commit while the first run for it is in progress. The second run waits for the first; it then fails before any push if the first run published the version tag for either image, and otherwise publishes the version tag for its own commit.
- After a partial publication, the version tag exists for one image only. A new release run for that version, on any commit, fails before any push because a version tag exists (FR-002); the documented recovery (FR-013) completes the pair.
- The release tag is pushed before the `main` run for the same commit has started (for example together with the commit). The release run goes first, finds no commit image and fails (User Story 2); after the `main` run has published the commit, the maintainer reruns the release run.
- The registry lookup of `sha-<commit>` or the version tag is inconclusive (network or permission error). The run fails before any push, as it does today.
- A Git tag that does not match `v<major>.<minor>.<patch>` (for example `v1.2` or `v1.2.3-rc1`) publishes no version tag; this is today's behaviour and does not change.
- A manual run started on a release Git tag is a release run; any other manual run follows the `main` rules (today's tag selection).
- While a run is in progress and another run that shares its commit or version tag is waiting, a third such run is queued. The run grouping can displace the waiting run without running it; a displaced run writes no tag, and the runbook says how to find and rerun it (a displaced release run in particular).
- The image named by `sha-<commit>` was published some time ago, and new vulnerabilities may have been found since. The release rescans it by its digest; a finding blocks the version tag. The fix is a new commit published from `main` and a release of that commit.
- The rescan cannot complete for one or both images (for example the published image cannot be pulled or the scanner fails). The release fails before adding the version tag to either image, as it does for a finding.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: For a release tag `v<major>.<minor>.<patch>` on a commit whose `sha-<commit>` image already exists, **Publish Images** MUST publish only the version tag for each image, only after the FR-012 preflight has passed for both images, pointing at the exact digest that `sha-<commit>` names and that the FR-011 scan checked, and MUST NOT build an image or push or otherwise rewrite `sha-<commit>`. After publishing, the run MUST verify that the version tag and `sha-<commit>` report the same digest.
- **FR-002**: A release run MUST fail before any push, for both images, when the version tag already exists for either image, leaving every existing tag unchanged.
- **FR-003**: When a release run's turn comes (FR-004) and the `sha-<commit>` image of the release commit is missing for one or both images, the release MUST fail before any build or push for both images, write no tag, and say in its job summary which image's commit image is missing and that the release run can be rerun after `main` has published the commit. The release path MUST NOT build an image.
- **FR-004**: Publications of the same commit (from `main`, a release tag or a manual start) MUST run one at a time, and so MUST release publications of the same version tag, even on different commits: a later run MUST NOT check, scan or push tags until the earlier run has finished, and a running publication MUST NOT be cancelled by a later run. A later release run whose version tag an earlier run published fails before any push (FR-002). Publications that share neither the commit nor the version tag MUST NOT wait for each other.
- **FR-005**: Runs for `main` commits MUST keep today's behaviour: check that `sha-<commit>` is free before building, build, scan for secrets and HIGH or CRITICAL vulnerabilities, publish, prove anonymous pull and report the digest. An existing `sha-<commit>` still fails the run before any push.
- **FR-006**: Every published tag MUST be proven pullable without credentials and its digest MUST be reported in the job summary, for both `main` publications and release publications.
- **FR-007**: The runtime and management images MUST follow the same rules. A `main` publication MUST keep deciding per image, from that image's own tags; a release publication MUST decide for the pair (FR-012).
- **FR-008**: Automated regression tests MUST cover, for both images: a release of an already published commit (the published digest is scanned and only the version tag is written, with that digest), a duplicate version tag (fails before any push), a scan finding on the published image (no version tag is written), a release of an unpublished commit (fails before any build or push, with the FR-003 summary), the FR-012 pair preflight (each blocking reason, for each image, leaves the version tag unwritten for both images and names the blocking image), the FR-013 partial-publication report, and the run grouping of FR-004 (same commit serialized, same version tag serialized across commits, runs that share neither independent, running publications never cancelled).
- **FR-009**: The image publishing runbook MUST describe the release flow, the pair preflight and rescan before a version tag, the FR-003 failure and its recovery, the FR-013 partial publication and its recovery, how runs for the same commit and release runs for the same version tag are serialized (including a release Git tag moved to another commit), and how to find and rerun a waiting run that another pending run displaced, a release run in particular. It MUST drop the instruction that operators prevent overlapping publishers by hand.
- **FR-010**: The workflow MUST NOT gain any step that deletes or prunes package versions, and MUST keep its permissions (`contents: read`, plus `packages: write` for the publishing jobs only).
- **FR-011**: Before adding a version tag, a release run MUST scan the exact published image that `sha-<commit>` names, by its digest, with the same pinned scanner and policy as a `main` run (secrets and HIGH or CRITICAL vulnerabilities), and MUST fail before adding the version tag on any finding. A finding, or a scan that cannot complete, for either image blocks the version tag for both images (FR-012).
- **FR-012**: Before pushing the version tag for either image, a release run MUST confirm for both the runtime and management images that `sha-<commit>` exists (FR-003), that the version tag is free (FR-002) and that the FR-011 rescan is clean. If any check fails or is inconclusive for either image, the release MUST fail before any push, write no tag for either image, and name in its job summary the blocking image or images and the reason.
- **FR-013**: When the preflight has passed but the publication fails after a version tag was pushed (for example a registry error between the two pushes, or a failed anonymous-pull or digest check afterwards), the run MUST fail and its job summary MUST report a partial publication, distinct from a preflight failure, that says for each image whether its version tag was written and verified. The runbook MUST document a recovery that completes the missing or unverified publication at the digest the preflight checked and never rewrites or deletes an existing tag.

### Key Entities

- **Published image**: an application image (runtime or management) in the container registry, identified by its path and an immutable tag, with a digest. Public.
- **Commit tag** (`sha-<40 hex>`): the tag a `main` publication writes for the commit it built. Written at most once, only by a non-release publication that built the commit.
- **Version tag** (`v<major>.<minor>.<patch>`): the tag a release publication writes. Written at most once per image, for both images or neither (until the recovery of a partial publication completes the pair), and names the same digest as the commit tag of the release commit.
- **Release preflight**: the checks a release run makes for both images before writing any version tag: commit image present, version tag free, rescan clean.
- **Publication run**: one **Publish Images** run for one Git ref (`main`, a release tag, or a manual start) and one commit. Runs for the same commit take turns, and so do release runs for the same version tag.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A release of a commit that `main` already published succeeds for 2 of 2 images, and for each image the version tag and `sha-<commit>` report the same digest, which is the digest the release scanned.
- **SC-002**: In 100% of regression test cases, for both images, no existing tag is written a second time, a duplicate version tag fails before any push, and a scan finding, a missing commit image or an existing version tag for either image leaves the version tag unwritten for both images.
- **SC-003**: Two runs for the same commit, or two release runs for the same version tag, started within the same minute never run their tag check, scan and push steps at the same time, and each tag of each image is written at most once; runs that share neither the commit nor the version tag are never delayed by each other.
- **SC-004**: `main` publications behave as before: the existing published-image tests and project checks pass unchanged, apart from tests that assert the old release tag selection or run grouping.

## Assumptions

- Release tags are normally cut on commits that `main` already published, so User Story 1 is the main path.
- A release names one version of the whole application, and environments pin both images together, so a version tag belongs on both images or neither. Pushes to two packages cannot be atomic: the pair preflight makes a release all-or-nothing up to the first push, and FR-013 covers a failure after it.
- The registry (GitHub Container Registry) offers no write that refuses to replace an existing tag, so preventing double writes relies on not running publications of the same commit at the same time, plus the existing free-tag check (see the one-time copy section of `docs/runbooks/image-publishing.md`).
- Adding a version tag to an existing image does not need the image's build inputs again; it reuses the registry content of `sha-<commit>`.
- The published-image checks keep accepting only the organization path and the `sha-<40 hex>` and `v<major>.<minor>.<patch>` tag forms (feature 098).
- Deleting or moving a published tag stays a manual maintainer decision outside this workflow.
