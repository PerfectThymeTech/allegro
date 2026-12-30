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
    "security": {"value": "no", "fact": "A release still scans exactly the published image with the same rules before it adds the version. Sign-in, permissions and pinned tools stay as they are."},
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

## Clarifications

### Session 2026-12-30

[Answers by @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/631#issuecomment-8220066928) to round 1 (P102C1):

- Q: What should a release do when both images already have the version with the
  right digest? → A: It succeeds without writing. Only another digest fails.
- Q: Should a release scan the published image again before it adds the version? →
  A: Yes, the same scan with the same rules, on exactly the published image.
- Q: If only one of the two images can get the version, should that one still get
  it? → A: No. The release looks at both first. The scan counts for each image alone.
- Q: Is a run that a person starts by hand on a release tag a release? → A: Yes. The
  tag decides, as today (agent decision Q4).
- Q: What if the registry gives an unclear answer to the job of only one image? → A:
  This job fails without writing. The other image can get the version, and running
  the release again adds the missing one (agent decision Q5).
- Q: What happens to a third run for the same commit? → A: GitHub's default stays: it
  replaces the run that still waits, which can be run again. Keeping every waiting
  run needs a change outside the limits of the issue (agent decision Q6).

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
5. **Given** both images have the version with the right digest, **When** the
   release runs again, **Then** it succeeds and writes nothing. It still checks the
   pull without signing in and reports the digests.
6. **Given** only one image is ready, because the other isn't published or has the
   version with another digest, **When** the release runs, **Then** it fails and
   neither image gets the version.
7. **Given** the scan finds a secret or a HIGH or CRITICAL vulnerability in a
   published image, **When** the release runs, **Then** this image doesn't get the
   version.

### User Story 2 - Overlapping runs (Priority: P2)

As a maintainer, I can push to `main` and release the same commit right away
without two runs writing the same tag.

**Why this priority**: It protects the rule that a tag is never overwritten.

**Independent Test**: Check how the runs for the same commit and for different
commits are grouped.

**Acceptance Scenarios**:

1. **Given** two runs for the same commit, **When** they overlap, **Then** they run
   one after the other, and neither is canceled.
2. **Given** runs for different commits, **When** they overlap, **Then** they
   neither block nor cancel each other.

### Edge Cases

- Writing fails for one image after both were ready: the other one can have the
  version already. Running the release again adds the missing one.
- The scan stops one image: the other one can still get the version. The commit
  can't be released completely. A fixed commit needs a new version, because a
  release tag is never moved.
- `main` published only one image: run the failed job for `main` again, then run
  the release again.
- The registry can't be reached or gives an unexpected answer: the job fails without
  writing. It doesn't claim that the commit is unpublished. If the job of the other
  image got clear answers, that image can have the version already. Running the
  release again adds the missing one.
- A third run for the same commit starts while the second one still waits: GitHub
  cancels the waiting one, which hasn't written anything. A person runs it again.
- The release run starts before the run for `main`: it fails with the sentence of
  scenario 2, and running it again later succeeds.

## Requirements

### Functional Requirements

- **FR-001**: A release MUST add only the version tag to each image that `main`
  published for the commit. The tag MUST have the digest of `sha-<commit>`, and
  the run MUST NOT build an image.
- **FR-002**: A release MUST look at both images before it writes. If
  `sha-<commit>` doesn't exist for one of them, it MUST fail without writing to
  either, with one sentence that says to publish the commit from `main` first and
  then run the release again.
- **FR-003**: If one of the two images has the version with another digest, the
  release MUST fail without writing to either. An existing tag MUST never be
  overwritten.
- **FR-004**: A release that runs again MUST leave a version tag with the right
  digest as it is, and add the version to an image that misses it. If neither
  misses it, the run MUST succeed without writing.
- **FR-005**: Two runs for the same commit MUST run one after the other, without
  either being canceled. A run that has started MUST never be canceled by another
  one. Runs for different commits MUST NOT block or cancel each other.
- **FR-006**: When the job of an image gets an unclear answer of the registry, for
  either image, it MUST fail without writing.
- **FR-007**: The check that both tags can be pulled without signing in and the
  report of the digests MUST stay as they are, also for a release. All runs that
  aren't a release MUST build, scan and publish as today.
- **FR-008**: The guide for image publishing MUST describe the release, what to do
  when it fails, and how overlapping runs behave, including a waiting run that a
  third one replaces. It MUST say that a release tag is never moved.
- **FR-009**: Before a release adds the version to an image, it MUST scan exactly
  the published image with the rules of today. A finding MUST stop the version for
  this image. An image that has the version already needs no new scan.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Automated tests cover every scenario of story 1 and the unclear
  answer of the registry. Those for the reported failure fail without the change.
- **SC-002**: An automated test shows that runs are grouped by commit, that a
  running one is never canceled, and that the permissions haven't changed.
- **SC-003**: In the first real release, both images show the version with the
  same digest as `sha-<commit>` in the run's digest report.

## Assumptions

- A release is a run for a tag `v<major>.<minor>.<patch>`, also when a person starts
  it by hand on this tag. Other runs by hand behave as today.
- A release uses the workflow of the tagged commit. A tag on a commit from before
  this change still runs the old workflow and fails as today.
- `sha-<commit>` in the registry is the proof that `main` published the commit. No
  other record is kept.
- A tag that starts with `v` but isn't `v<major>.<minor>.<patch>` is no release.
  It behaves as today.
- Moving a version tag to another commit while its first release still runs isn't
  protected. The issue decides that runs for different commits don't wait for each
  other. The guide says that a release tag is never moved.
- The repository has no release yet. SC-003 can only be checked with the first
  one, after the merge.
- Limits from the issue: only the publishing workflow, its check script, their
  tests and the documentation change. There is no journal, new storage, new
  permission or manual recovery path. The change uses the steps and scripts that
  exist, without a new workflow or action.
- The `int` environment keeps using the `sha-` tags. `int.tfvars.json` stays as it is.
- The answers in the closed pull request #196 belong to the text that the issue
  replaced. They are background here, not decisions.
