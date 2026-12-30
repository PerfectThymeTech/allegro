# Feature Specification: A release adds its version to the published images

**Issue**: [#102](https://github.com/PerfectThymeTech/allegro/issues/102)

**Observed behavior**: A release of a commit that `main` has published fails,
because the commit's own tag exists already. The version is never published. The
runs for `main` and for a release of the same commit can also overlap, find the
same tag free and both write it.

**Expected behavior**: A release only adds its version to the images that `main`
published, without a new build. Runs for the same commit wait for each other.

```sdd-scope
{
  "repair": true,
  "expected": "Releasing a commit that main has published adds the version tag to both images with the digest they already have, and runs for the same commit never write at the same time.",
  "source": {
    "kind": "spec",
    "revision": "2aa2aa59bd2939d5adef9716c3a8b5eda75bf158",
    "reference": "specs/098-fix-image-publish-path/spec.md#FR-002",
    "authority": "Approved and merged spec of issue 98: a published tag is never overwritten, and a run fails before pushing when a tag exists. It leaves overlapping runs to issue 102."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Public version tags appear on the published images."},
    "intentChanged": {"value": "yes", "fact": "A release of a commit that main hasn't published fails now. Scenario 2 of story 1 in spec 098 let the release build and publish it."},
    "interaction": {"value": "no", "fact": "No user interface is involved. Maintainers push a release tag as before."},
    "interface": {"value": "no", "fact": "Image addresses, tag formats and the events that start a run stay the same."},
    "data": {"value": "no", "fact": "No stored application data is involved."},
    "access": {"value": "no", "fact": "The issue rules out new permissions. The run keeps read access to the source and write access to the packages."},
    "security": {"value": "unknown", "fact": "A release no longer builds an image. Whether it still scans the published one before adding the version is open (Q2)."},
    "privacy": {"value": "no", "fact": "Nothing personal is read, stored or printed."},
    "breaking": {"value": "no", "fact": "The repository has no version tag yet, so nobody relies on a release that builds its own images."},
    "destructive": {"value": "no", "fact": "No tag or image is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous run. Published tags stay, as today."}
  }
}
```

**Feature Branch**: `copilot/fix-release-version-tag-issue` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "[Bug]: A release can't add its version tag to a published image, and two runs can write the same tag"

**Restores**: FR-002 of [`specs/098-fix-image-publish-path`](../098-fix-image-publish-path/spec.md),
which left overlapping runs to this issue, and FR-036 of
[`specs/004-int-environment-setup`](../004-int-environment-setup/spec.md): every
image gets its version tag. It replaces scenario 2 of story 1 in spec 098.

Acceptance scenarios: stories 1 and 2 below, in particular the release of an unpublished commit, which now fails.

## User Scenarios & Testing

### User Story 1 - Release a published commit (Priority: P1)

As a maintainer, I push a release tag such as `v1.2.3` on a commit that `main`
has published, and both images get this version.

**Why this priority**: This is the normal release, and it can't succeed today.

**Independent Test**: Run a release against a stand-in registry in each of the
states below, and check what is written.

**Acceptance Scenarios**:

1. **Given** a commit that `main` has published, **When** its release tag is
   pushed, **Then** only the version tag is added, with exactly the digest of
   `sha-<commit>`, and nothing is built.
2. **Given** a commit that `main` hasn't published, **When** a release tag is
   pushed, **Then** the run fails, writes nothing and says in one sentence:
   publish the commit from `main` first, then run the release again.
3. **Given** a version tag that exists with another digest, **When** the release
   runs, **Then** it fails before it writes anything.
4. **Given** one image has the version with the right digest and the other
   doesn't have it, **When** the release runs again, **Then** the missing one is
   added and the other stays as it is.

### User Story 2 - Overlapping runs (Priority: P2)

As a maintainer, I can push to `main` and release the same commit right away
without two runs writing the same tag.

**Why this priority**: It protects the rule that a tag is never overwritten.

**Independent Test**: Check how the runs for the same commit and for different
commits are grouped.

**Acceptance Scenarios**:

1. **Given** two or more runs for the same commit, **When** they overlap, **Then**
   they run one after the other, and none is canceled.
2. **Given** runs for different commits, **When** they overlap, **Then** they
   neither block nor cancel each other.

### Edge Cases

- Only one of the two images can get the version, for example because `main`
  published only that one: the release fails. Whether the image that is ready
  still gets the version is open (Q3).
- Both images have the version with the right digest already: nothing is written.
  Whether the run succeeds or fails is open (Q1).
- The registry can't be reached or gives an unexpected answer: the run fails
  without writing. It doesn't claim that the commit is unpublished.
- The release run starts before the run for `main`: it fails with the sentence of
  scenario 2, and running it again later succeeds.

## Requirements

### Functional Requirements

- **FR-001**: A release MUST add only the version tag to each image that `main`
  published for the commit. The tag MUST have the digest of `sha-<commit>`, and
  the run MUST NOT build an image.
- **FR-002**: If `sha-<commit>` doesn't exist for an image, the release MUST fail
  before it writes to that image, with one sentence that says to publish the
  commit from `main` first and then run the release again.
- **FR-003**: A version tag that exists with another digest MUST fail the release
  before it writes anything. An existing tag MUST never be overwritten.
- **FR-004**: A release that runs again MUST leave a version tag with the right
  digest as it is, and add the version to an image that misses it.
- **FR-005**: Runs for the same commit MUST run one after the other, without a
  waiting or running one being canceled. Runs for different commits MUST NOT
  block or cancel each other.
- **FR-006**: An unclear answer of the registry MUST fail the run without writing.
- **FR-007**: The check that both tags can be pulled without signing in and the
  report of the digests MUST stay as they are, also for a release. Runs for
  `main` and manual runs MUST build, scan and publish as today.
- **FR-008**: The guide for image publishing MUST describe the release, what to do
  when it fails, and how overlapping runs behave.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Automated tests cover every scenario of story 1 and the unclear
  answer of the registry. Those for the reported failure fail without the change.
- **SC-002**: An automated test shows that runs are grouped by commit, that none
  is canceled, and that the permissions haven't changed.
- **SC-003**: In the first real release, both images show the version with the
  same digest as `sha-<commit>` in the run's digest report.

## Assumptions

- `sha-<commit>` in the registry is the proof that `main` published the commit. No
  other record is kept.
- A tag that starts with `v` but isn't `v<major>.<minor>.<patch>` is no release.
  It behaves as today.
- Moving a version tag to another commit while its first release still runs isn't
  protected. The issue decides that runs for different commits don't wait for each
  other. The guide says not to move a release tag.
- The repository has no release yet. SC-003 can only be checked with the first
  one, after the merge.
- Limits from the issue: only the publishing workflow, its check script, their
  tests and the documentation change. There is no journal, new storage, new
  permission or manual recovery path.
- The answers in the closed pull request #196 belong to the text that the issue
  replaced. They are background here, not decisions.
